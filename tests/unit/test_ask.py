import pytest

from config import MissingAPIKeyError
from db import run_query
from tools.ask import ask_data, extract_sql
from tools.llm import LLMError


class FakeLLM:
    """Stands in for llm.complete: returns scripted replies, records prompts."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def __call__(self, system, user, **kwargs):
        self.calls.append((system, user))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


@pytest.mark.parametrize(
    "text, expected",
    [
        ("```sql\nSELECT 1\n```", "SELECT 1"),
        ("```\nSELECT 1\n```", "SELECT 1"),
        ("Here you go:\n```sql\nSELECT 1;\n```\nHope it helps", "SELECT 1;"),
        ("SELECT 1", "SELECT 1"),
    ],
)
def test_extract_sql(text, expected):
    assert extract_sql(text) == expected


def test_happy_path(sample_db):
    fake = FakeLLM(
        "```sql\nSELECT Name FROM Artist ORDER BY ArtistId\n```",
        "There are three artists.",
    )
    result = ask_data("List the artists", complete=fake, db_path=sample_db)

    assert "There are three artists." in result
    assert "SQL used:" in result
    assert "AC/DC" in result
    assert "TABLE Artist" in fake.calls[0][0]       # schema is in the system prompt
    assert fake.calls[0][1] == "List the artists"
    assert "AC/DC" in fake.calls[1][1]              # data is passed to the summarizer


def test_bad_sql_is_retried_once_with_the_error(sample_db):
    fake = FakeLLM(
        "SELECT * FROM NoSuchTable",
        "SELECT Name FROM Artist ORDER BY ArtistId",
        "Three artists.",
    )
    result = ask_data("List the artists", complete=fake, db_path=sample_db)

    assert "Three artists." in result
    assert len(fake.calls) == 3
    assert "no such table" in fake.calls[1][1]


def test_unsafe_sql_from_the_model_is_blocked(sample_db):
    fake = FakeLLM("DROP TABLE Artist", "DROP TABLE Artist")
    result = ask_data("Delete everything", complete=fake, db_path=sample_db)

    assert result.startswith("Error")
    assert len(fake.calls) == 2                     # one try + one retry, no summary
    assert run_query("SELECT COUNT(*) FROM Artist", db_path=sample_db).rows == [(3,)]


def test_model_can_refuse_unanswerable_questions(sample_db):
    fake = FakeLLM("CANNOT_ANSWER: There is no weather data.")
    result = ask_data("What's the weather?", complete=fake, db_path=sample_db)

    assert "weather" in result
    assert len(fake.calls) == 1


def test_llm_failure_becomes_error_text(sample_db):
    fake = FakeLLM(LLMError("boom"))
    result = ask_data("List the artists", complete=fake, db_path=sample_db)
    assert result.startswith("Error:") and "boom" in result


def test_missing_key_becomes_error_text(sample_db):
    fake = FakeLLM(MissingAPIKeyError("No LLM API key found."))
    result = ask_data("List the artists", complete=fake, db_path=sample_db)
    assert result.startswith("Error:") and "API key" in result


def test_empty_question_never_calls_the_model(sample_db):
    fake = FakeLLM()
    assert ask_data("   ", complete=fake, db_path=sample_db).startswith("Error")
    assert fake.calls == []


def test_summary_failure_still_returns_the_data(sample_db):
    fake = FakeLLM("SELECT Name FROM Artist ORDER BY ArtistId", LLMError("down"))
    result = ask_data("List the artists", complete=fake, db_path=sample_db)
    assert "Could not summarize" in result
    assert "AC/DC" in result