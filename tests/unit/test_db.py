import shutil
import sqlite3
import pytest

from db import (
    QueryError,
    QueryTimeoutError,
    UnsafeSQLError,
    get_connection,
    get_schema_text,
    run_query,
    validate_sql,
)


# ------------------------------------------------------ validate_sql
@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM Artist",
        "select * from Artist;",                         # lowercase + trailing ;
        "SELECT 'AC;DC' AS x",                           # ; inside a string
        'SELECT 1 AS "Update"',                          # keyword as quoted identifier
        "SELECT 1 -- drop table Artist",                 # keyword inside a comment
        "SELECT replace('abc', 'a', 'x')",               # replace() is a normal function
        "WITH t AS (SELECT 1 AS n) SELECT n FROM t",     # CTE
    ],
)
def test_validate_accepts_safe_selects(sql):
    assert validate_sql(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "   ",
        "DROP TABLE Artist",
        "DELETE FROM Artist",
        "INSERT INTO Artist (Name) VALUES ('x')",
        "UPDATE Artist SET Name = 'x'",
        "REPLACE INTO Artist (ArtistId, Name) VALUES (1, 'x')",
        "SELECT 1; DROP TABLE Artist",                   # two statements
        "PRAGMA table_info(Artist)",
        "ATTACH DATABASE 'other.db' AS other",
        "WITH t AS (SELECT 1) DELETE FROM Artist",       # write hidden behind WITH
    ],
)
def test_validate_rejects_unsafe_sql(sql):
    with pytest.raises(UnsafeSQLError):
        validate_sql(sql)


def test_validate_returns_cleaned_sql():
    assert validate_sql("  SELECT 1;  ") == "SELECT 1"


# ------------------------------------------------------- connection
def test_connection_is_read_only(sample_db):
    conn = get_connection(sample_db)
    try:
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("INSERT INTO Artist (Name) VALUES ('Nope')")
    finally:
        conn.close()
    assert run_query("SELECT COUNT(*) FROM Artist", db_path=sample_db).rows == [(3,)]


def test_missing_database_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        get_connection(tmp_path / "nope.sqlite")


def test_path_with_spaces_works(sample_db, tmp_path):
    # Your real project folder is "MIS 769 Teach Back", so spaces must work.
    folder = tmp_path / "MIS 769 Teach Back" / "data"
    folder.mkdir(parents=True)
    spaced = folder / "chinook copy.sqlite"
    shutil.copy(sample_db, spaced)
    assert run_query("SELECT COUNT(*) FROM Artist", db_path=spaced).rows == [(3,)]


# -------------------------------------------------------- run_query
def test_run_query_returns_columns_and_rows(sample_db):
    result = run_query("SELECT Name FROM Artist ORDER BY ArtistId", db_path=sample_db)
    assert result.columns == ["Name"]
    assert result.rows == [("AC/DC",), ("Accept",), ("Aerosmith",)]
    assert result.row_count == 3
    assert result.truncated is False


def test_run_query_join_and_as_dicts(sample_db):
    result = run_query(
        "SELECT Artist.Name AS artist, Album.Title AS album "
        "FROM Album JOIN Artist ON Album.ArtistId = Artist.ArtistId "
        "ORDER BY Album.AlbumId",
        db_path=sample_db,
    )
    assert result.as_dicts()[0] == {"artist": "AC/DC", "album": "Highway"}
    assert result.row_count == 4


def test_run_query_caps_rows_and_flags_truncation(sample_db):
    sql = (
        "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 500) "
        "SELECT i FROM n"
    )
    result = run_query(sql, max_rows=10, db_path=sample_db)
    assert result.row_count == 10
    assert result.truncated is True


def test_exactly_max_rows_is_not_truncated(sample_db):
    sql = (
        "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 10) "
        "SELECT i FROM n"
    )
    result = run_query(sql, max_rows=10, db_path=sample_db)
    assert result.row_count == 10
    assert result.truncated is False


def test_unsafe_sql_is_rejected_and_data_survives(sample_db):
    with pytest.raises(UnsafeSQLError):
        run_query("DROP TABLE Artist", db_path=sample_db)
    assert run_query("SELECT COUNT(*) FROM Artist", db_path=sample_db).rows == [(3,)]


def test_sql_errors_become_query_errors(sample_db):
    with pytest.raises(QueryError, match="no such table"):
        run_query("SELECT * FROM NoSuchTable", db_path=sample_db)


def test_slow_query_times_out(sample_db):
    endless = (
        "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) "
        "SELECT COUNT(*) FROM n"
    )
    with pytest.raises(QueryTimeoutError):
        run_query(endless, timeout=0.2, db_path=sample_db)


# ----------------------------------------------------------- schema
def test_schema_text_lists_tables_columns_and_keys(sample_db):
    schema = get_schema_text(sample_db)
    assert "TABLE Album" in schema
    assert "TABLE Artist" in schema
    assert "AlbumId INTEGER PRIMARY KEY" in schema
    assert "ArtistId INTEGER NOT NULL -> Artist.ArtistId" in schema
    assert "sqlite_" not in schema