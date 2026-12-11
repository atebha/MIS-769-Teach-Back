import pytest

from server import mcp


@pytest.fixture(autouse=True)
def use_sample_db(sample_db, monkeypatch):
    """Point the tools at the tiny test database instead of the real one."""
    monkeypatch.setattr("db.DB_PATH", sample_db)


async def test_tools_are_registered():
    names = {tool.name for tool in await mcp.list_tools()}
    assert {"get_schema", "run_readonly_sql", "ask_data"} <= names


async def test_every_tool_has_a_description():
    for tool in await mcp.list_tools():
        assert tool.description and tool.description.strip()


async def test_get_schema_tool():
    result = await mcp.call_tool("get_schema", {})
    assert "TABLE Artist" in str(result)


async def test_run_readonly_sql_tool():
    result = await mcp.call_tool(
        "run_readonly_sql", {"sql": "SELECT Name FROM Artist ORDER BY ArtistId"}
    )
    assert "AC/DC" in str(result)


async def test_unsafe_sql_comes_back_as_error_text():
    result = await mcp.call_tool("run_readonly_sql", {"sql": "DROP TABLE Artist"})
    assert "Error" in str(result)


async def test_ask_data_tool(monkeypatch):
    replies = iter(["SELECT Name FROM Artist ORDER BY ArtistId", "There are three artists."])
    monkeypatch.setattr("tools.llm.complete", lambda system, user, **kw: next(replies))

    result = await mcp.call_tool("ask_data", {"question": "List the artists"})
    assert "AC/DC" in str(result)