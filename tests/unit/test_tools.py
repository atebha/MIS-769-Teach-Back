from db import QueryResult
from tools.query import format_result, run_readonly_sql


def test_format_result_builds_a_table():
    result = QueryResult(columns=["Name", "Total"], rows=[("AC/DC", 1.5), ("Accept", None)])
    text = format_result(result)
    assert "Name | Total" in text
    assert "AC/DC | 1.5" in text
    assert "Accept | NULL" in text
    assert "2 row(s)" in text


def test_format_result_flags_truncation():
    result = QueryResult(columns=["n"], rows=[(1,), (2,)], truncated=True)
    assert "more rows exist" in format_result(result)


def test_format_result_handles_no_rows():
    assert "0 rows" in format_result(QueryResult(columns=["n"], rows=[]))


def test_bad_sql_returns_error_text(sample_db):
    assert run_readonly_sql("DROP TABLE Artist", db_path=sample_db).startswith("Error:")


def test_missing_database_returns_error_text(tmp_path):
    assert run_readonly_sql("SELECT 1", db_path=tmp_path / "nope.sqlite").startswith("Error:")