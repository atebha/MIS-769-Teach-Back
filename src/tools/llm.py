"""Thin wrapper around the Anthropic API.

The rest of the project only calls complete(). Swapping providers later
means changing this one file. Never log or return the API key.
"""
from __future__ import annotations

import anthropic

from config import LLM_MAX_TOKENS, LLM_MODEL, get_api_key

REQUEST_TIMEOUT_SECONDS = 30.0


class LLMError(Exception):
    """The model call failed. The message is safe to show the user."""


def complete(
    system: str,
    user: str,
    *,
    max_tokens: int = LLM_MAX_TOKENS,
    model: str | None = None,
) -> str:
    """Send one prompt to the model and return its text reply.

    Raises MissingAPIKeyError (from config) if no key is stored, and
    LLMError if the request fails.
    """
    client = anthropic.Anthropic(api_key=get_api_key(), timeout=REQUEST_TIMEOUT_SECONDS)
    try:
        response = client.messages.create(
            model=model or LLM_MODEL,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
    except anthropic.APIError as exc:
        if getattr(exc, "status_code", None) == 401:
            raise LLMError(
                "The API key was rejected. Run `python src/config.py setup` "
                "to store a valid key."
            ) from exc
        raise LLMError(f"The model request failed ({type(exc).__name__}).") from exc

    return "".join(
        block.text for block in response.content if getattr(block, "type", None) == "text"
    )