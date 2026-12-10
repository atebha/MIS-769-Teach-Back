"""Launch the real server over stdio and call its tools, like a client would."""
import asyncio
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent.parent

# Run server.py with the same Python that runs this script (your tb environment).
params = StdioServerParameters(
    command=sys.executable,
    args=[str(ROOT / "src" / "server.py")],
)


def text_of(result) -> str:
    return "\n".join(getattr(block, "text", "") for block in result.content)


async def main() -> None:
    async with Client(stdio_client(params)) as client:
        tools = await client.list_tools()
        print("Tools:", [t.name for t in tools.tools], "\n")

        schema = await client.call_tool("get_schema", {})
        print("--- get_schema (first 600 chars) ---")
        print(text_of(schema)[:600], "\n")

        print("--- 5 artists ---")
        result = await client.call_tool(
            "run_readonly_sql", {"sql": "SELECT Name FROM Artist LIMIT 5"}
        )
        print(text_of(result), "\n")

        print("--- artists with the most albums ---")
        result = await client.call_tool(
            "run_readonly_sql",
            {
                "sql": (
                    "SELECT Artist.Name, COUNT(*) AS Albums "
                    "FROM Album JOIN Artist ON Album.ArtistId = Artist.ArtistId "
                    "GROUP BY Artist.ArtistId ORDER BY Albums DESC LIMIT 5"
                )
            },
        )
        print(text_of(result), "\n")

        print("--- unsafe SQL should be refused ---")
        result = await client.call_tool("run_readonly_sql", {"sql": "DROP TABLE Artist"})
        print(text_of(result))


if __name__ == "__main__":
    asyncio.run(main())