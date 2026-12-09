"""Read-only SQLite access for the Chinook MCP server.

Everything that touches the database goes through this module. The LLM
writes SQL, so that SQL is treated as untrusted: it is validated, run on a
read-only connection, and limited in rows and time.

Never print() in here (the MCP server uses stdout for its protocol).
"""
from __future__ import annotations

import re
import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from config import DB_PATH, MAX_ROWS, QUERY_TIMEOUT_SECONDS


# ------------------------------------------------------------ errors
class QueryError(Exception):
    """Base error. The message is safe to show the LLM so it can retry."""


class UnsafeSQLError(QueryError):
    """SQL was rejected before running (not a single read-only SELECT)."""


class QueryTimeoutError(QueryError):
    """Query ran longer than the allowed time."""


# -------------------------------------------------------- validation
# Strings, comments and quoted identifiers are removed before scanning,
# so a value like 'AC;DC' or a column named "Update" doesn't trigger a
# false rejection.
_NOISE = re.compile(
    r"""
    --[^\n]*              # line comment
    | /\*.*?\*/           # block comment
    | '(?:[^']|'')*'      # string literal
    | "(?:[^"]|"")*"      # quoted identifier
    | `[^`]*`             # backtick identifier
    | \[[^\]]*\]          # bracket identifier
    """,
    re.VERBOSE | re.DOTALL,
)

_FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|attach|detach|pragma|"
    r"vacuum|reindex|analyze)\b|\breplace\s+into\b",
    re.IGNORECASE,
)


def validate_sql(sql: str) -> str:
    """Return the cleaned SQL if it is a single SELECT, else raise UnsafeSQLError."""
    if not sql or not sql.strip():
        raise UnsafeSQLError("SQL is empty.")

    cleaned = sql.strip().rstrip(";").strip()
    scan = _NOISE.sub(" ", cleaned)

    if ";" in scan:
        raise UnsafeSQLError("Only one SQL statement is allowed.")
    if not re.match(r"\s*(select|with)\b", scan, re.IGNORECASE):
        raise UnsafeSQLError("Only SELECT queries are allowed.")
    match = _FORBIDDEN.search(scan)
    if match:
        raise UnsafeSQLError(f"Statement contains a forbidden keyword: {match.group(0).upper()}.")

    return cleaned


# -------------------------------------------------------- connection
def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Open the database read-only.

    Uses a file: URI with mode=ro, plus PRAGMA query_only as a second
    layer. Path.as_uri() percent-encodes spaces, which matters because
    the project folder name contains spaces.
    """
    path = Path(db_path or DB_PATH).resolve()
    if not path.exists():
        raise FileNotFoundError(
            f"Database not found at {path}. Put chinook.sqlite in the data/ "
            "folder or run ensure_database() from data.py."
        )
    conn = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only = ON")
    return conn


# ------------------------------------------------------------ queries
@dataclass(frozen=True)
class QueryResult:
    columns: list[str]
    rows: list[tuple]
    truncated: bool = False   # True if more rows existed than max_rows

    @property
    def row_count(self) -> int:
        return len(self.rows)

    def as_dicts(self) -> list[dict]:
        return [dict(zip(self.columns, row)) for row in self.rows]


def run_query(
    sql: str,
    *,
    max_rows: int = MAX_ROWS,
    timeout: float = QUERY_TIMEOUT_SECONDS,
    db_path: Path | str | None = None,
) -> QueryResult:
    """Validate and run a SELECT, returning at most max_rows rows."""
    clean = validate_sql(sql)

    deadline = time.monotonic() + timeout
    timed_out = False

    def _check_deadline() -> int:
        nonlocal timed_out
        if time.monotonic() > deadline:
            timed_out = True
            return 1          # non-zero tells SQLite to abort the query
        return 0

    with closing(get_connection(db_path)) as conn:
        conn.set_progress_handler(_check_deadline, 10_000)
        try:
            cursor = conn.execute(clean)
            fetched = cursor.fetchmany(max_rows + 1)   # +1 detects truncation
            columns = [d[0] for d in cursor.description or []]
        except sqlite3.Error as exc:
            if timed_out:
                raise QueryTimeoutError(
                    f"Query exceeded the {timeout}s time limit."
                ) from exc
            raise QueryError(f"SQL error: {exc}") from exc

    truncated = len(fetched) > max_rows
    return QueryResult(
        columns=columns,
        rows=[tuple(r) for r in fetched[:max_rows]],
        truncated=truncated,
    )


# ------------------------------------------------------------- schema
def get_schema_text(db_path: Path | str | None = None) -> str:
    """Describe tables/views as compact text for the LLM prompt.

    Example output:
        TABLE Album
          AlbumId INTEGER PRIMARY KEY
          Title NVARCHAR(160) NOT NULL
          ArtistId INTEGER NOT NULL -> Artist.ArtistId
    """
    blocks: list[str] = []
    with closing(get_connection(db_path)) as conn:
        objects = conn.execute(
            "SELECT name, type FROM sqlite_master "
            "WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%' "
            "ORDER BY type, name"
        ).fetchall()

        for name, kind in objects:
            quoted = name.replace('"', '""')

            # foreign_key_list rows: (id, seq, table, from, to, ...)
            fks = {
                row[3]: f"{row[2]}.{row[4] or ''}".rstrip(".")
                for row in conn.execute(f'PRAGMA foreign_key_list("{quoted}")')
            }

            lines = [f"{kind.upper()} {name}"]
            for _cid, col, ctype, notnull, _default, pk in conn.execute(
                f'PRAGMA table_info("{quoted}")'
            ):
                parts = [f"  {col} {ctype or ''}".rstrip()]
                if pk:
                    parts.append("PRIMARY KEY")
                elif notnull:
                    parts.append("NOT NULL")
                if col in fks:
                    parts.append(f"-> {fks[col]}")
                lines.append(" ".join(parts))
            blocks.append("\n".join(lines))

    return "\n\n".join(blocks)