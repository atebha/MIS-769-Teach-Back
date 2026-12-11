"""MCP server entry point. Keep this file thin: wiring only."""
import logging
import sys

from mcp.server.mcpserver import MCPServer

from data import ensure_database
from tools import ask, query, schema

# stdout carries the MCP protocol, so log to stderr only. Never print().
logging.basicConfig(level=logging.INFO, stream=sys.stderr)
log = logging.getLogger("chinook-mcp")

mcp = MCPServer("chinook")


@mcp.tool()
def get_schema() -> str:
    """Describe the Chinook music-store database: every table, its columns,
    primary keys and foreign keys. Call this first, before writing SQL."""
    return schema.get_schema()


@mcp.tool()
def run_readonly_sql(sql: str) -> str:
    """Run one read-only SQLite SELECT query against the Chinook database and
    return the rows as a text table. Only a single SELECT (or WITH ... SELECT)
    statement is allowed, results are capped, and long queries time out. If the
    query fails, the error message explains why so you can correct it."""
    return query.run_readonly_sql(sql)


@mcp.tool()
def ask_data(question: str) -> str:
    """Answer a plain-English question about the Chinook music store (artists,
    albums, tracks, customers, invoices, sales). An LLM inside this server writes
    the SQL, runs it read-only, and summarizes the result. Returns a short answer,
    the SQL that was used, and the data rows so the answer can be checked."""
    return ask.ask_data(question)


def main() -> None:
    try:
        ensure_database()
    except Exception as exc:  # the tools will report a readable error instead
        log.warning("Could not prepare the database: %s", exc)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()