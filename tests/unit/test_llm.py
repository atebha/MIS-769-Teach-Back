from types import SimpleNamespace

import anthropic
import pytest

import tools.llm as llm
from config import MissingAPIKeyError


class FakeMessages:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.kwargs = response, error, None

    def create(self, **kwargs):
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return self.response


class ApiFailure(anthropic.APIError):
    """An API error we can build without a real HTTP response."""

    def __init__(self, status_code=None):
        Exception.__init__(self, "simulated failure")
        self.status_code = status_code


def install(monkeypatch, messages):
    captured = {}

    def fake_client(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(messages=messages)

    monkeypatch.setattr(llm, "get_api_key", lambda: "test-key")
    monkeypatch.setattr(llm.anthropic, "Anthropic", fake_client)
    return captured


def test_complete_returns_text_and_sends_prompt(monkeypatch):
    response = SimpleNamespace(content=[SimpleNamespace(type="text", text="SELECT 1")])
    messages = FakeMessages(response=response)
    captured = install(monkeypatch, messages)

    assert llm.complete("sys prompt", "question") == "SELECT 1"
    assert captured["api_key"] == "test-key"
    assert messages.kwargs["system"] == "sys prompt"
    assert messages.kwargs["messages"] == [{"role": "user", "content": "question"}]


def test_rejected_key_gives_helpful_error_without_leaking_key(monkeypatch):
    install(monkeypatch, FakeMessages(error=ApiFailure(status_code=401)))
    with pytest.raises(llm.LLMError, match="rejected") as info:
        llm.complete("s", "u")
    assert "test-key" not in str(info.value)


def test_other_api_errors_become_llm_error(monkeypatch):
    install(monkeypatch, FakeMessages(error=ApiFailure(status_code=500)))
    with pytest.raises(llm.LLMError, match="failed"):
        llm.complete("s", "u")


def test_missing_key_propagates(monkeypatch):
    def no_key():
        raise MissingAPIKeyError("No LLM API key found.")

    monkeypatch.setattr(llm, "get_api_key", no_key)
    with pytest.raises(MissingAPIKeyError):
        llm.complete("s", "u")