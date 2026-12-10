"""Read-only SQL tool logic (no MCP imports)."""
from __future__ import annotations

from pathlib import Path

from db import QueryError, QueryResult, run_query


def format_result(result: QueryResult) -> str:
    """Render a result as a compact text table an LLM can read easily."""
    if not result.columns:
        return "Query ran but returned no columns."
    if not result.rows:
        return "0 rows returned.\nColumns: " + ", ".join(result.columns)

    def cell(value) -> str:
        return "NULL" if value is None else str(value).replace("\n", " ")

    lines = [
        " | ".join(result.columns),
        " | ".join("---" for _ in result.columns),
    ]
    lines += [" | ".join(cell(v) for v in row) for row in result.rows]

    footer = f"{result.row_count} row(s)"
    if result.truncated:
        footer = (
            f"Showing the first {result.row_count} rows; more rows exist. "
            "Narrow the query with filters or a smaller LIMIT."
        )
    return "\n".join(lines + ["", footer])


def run_readonly_sql(sql: str, db_path: Path | str | None = None) -> str:
    """Run a SELECT and return a text table, or an error message the LLM can act on."""
    try:
        return format_result(run_query(sql, db_path=db_path))
    except (QueryError, FileNotFoundError) as exc:
        return f"Error: {exc}"