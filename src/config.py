"""Central settings for the Chinook MCP server.

IMPORTANT: this module is imported by the MCP server, which talks over
stdout. Never print() from anything the server imports. Only the setup
CLI at the bottom of this file prints, and it runs in your own terminal.
"""
from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

import keyring
from keyring.errors import KeyringError

# ---------------------------------------------------------------- paths
# This file lives in <project>/src/, so the project root is two levels up.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(
    os.getenv("CHINOOK_DB_PATH", PROJECT_ROOT / "data" / "chinook.sqlite")
    )

# ------------------------------------------------------- query safety
MAX_ROWS = 200                 # cap on rows returned from any query
QUERY_TIMEOUT_SECONDS = 5      # enforce in db.py (e.g. via a progress handler)

# ------------------------------------------------------------- LLM
LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-5-5")  # change to your provider's model
LLM_MAX_TOKENS = 1000

# --------------------------------------------------------- API key
API_KEY_ENV_VAR = "LLM_API_KEY"
KEYRING_SERVICE = "chinook-mcp"
KEYRING_USERNAME = "llm-api-key"


class MissingAPIKeyError(RuntimeError):
    """Raised when no API key is available from the env var or keychain."""


def get_api_key() -> str:
    """Return the LLM API key.

    Lookup order:
      1. LLM_API_KEY environment variable (e.g. set in the MCP client config)
      2. The OS keychain (saved earlier by `python src/config.py setup`)
    """
    key = os.getenv(API_KEY_ENV_VAR, "").strip()
    if key:
        return key

    try:
        key = (keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME) or "").strip()
    except KeyringError:
        key = ""
    if key:
        return key

    raise MissingAPIKeyError(
        "No LLM API key found. Run `python src/config.py setup` in a terminal "
        f"to store one, or set the {API_KEY_ENV_VAR} environment variable in "
        "your MCP client config."
    )


def save_api_key(key: str) -> None:
    """Store the key in the OS keychain."""
    key = key.strip()
    if not key:
        raise ValueError("API key cannot be empty.")
    keyring.set_password(KEYRING_SERVICE, KEYRING_USERNAME, key)


def delete_api_key() -> None:
    """Remove the stored key from the OS keychain (no error if absent)."""
    try:
        keyring.delete_password(KEYRING_SERVICE, KEYRING_USERNAME)
    except keyring.errors.PasswordDeleteError:
        pass


# ------------------------------------------------------- setup CLI
def _cli(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else "setup"

    if command == "setup":
        key = getpass.getpass("Paste your LLM API key (input is hidden): ")
        try:
            save_api_key(key)
        except ValueError as exc:
            print(f"Not saved: {exc}")
            return 1
        print("API key saved to your system keychain.")
        return 0

    if command == "delete":
        delete_api_key()
        print("API key removed from your system keychain.")
        return 0

    print("Usage: python src/config.py [setup|delete]")
    return 1


if __name__ == "__main__":
    sys.exit(_cli(sys.argv))