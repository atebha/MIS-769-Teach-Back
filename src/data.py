"""Makes sure the Chinook SQLite file exists (downloads it if missing)."""
from __future__ import annotations

import urllib.request
from pathlib import Path

from config import DB_PATH

# "latest" only works while the newest release still includes this asset.
# If it ever breaks, pin this to a specific release tag.
DB_URL = (
    "https://github.com/lerocha/chinook-database/releases/latest/download/"
    "Chinook_Sqlite.sqlite"
)

_SQLITE_MAGIC = b"SQLite format 3\x00"


def _looks_like_sqlite(path: Path) -> bool:
    with path.open("rb") as f:
        return f.read(16) == _SQLITE_MAGIC


def ensure_database(db_path: Path | str | None = None, url: str = DB_URL) -> Path:
    """Return the database path, downloading the file first if it is missing."""
    path = Path(db_path or DB_PATH)
    if path.exists():
        return path

    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    try:
        urllib.request.urlretrieve(url, partial)
        if not _looks_like_sqlite(partial):
            raise RuntimeError(
                f"Downloaded file from {url} is not a SQLite database."
            )
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)
    return path