"""Schema tool logic (no MCP imports)."""
from __future__ import annotations

from pathlib import Path

from db import get_schema_text


def get_schema(db_path: Path | str | None = None) -> str:
    return get_schema_text(db_path)