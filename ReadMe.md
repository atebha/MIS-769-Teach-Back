# Chinook MCP Server

![CI](https://github.com/<your-username>/<repo-name>/actions/workflows/ci.yml/badge.svg)

# Summary

This is the final project for MIS 769 - Big Data. The group will be teaching the class how to build and deploy a Model Context Protocol (MCP) server.

This project uses an MCP server to explore sales data from [Chinook](https://www.kaggle.com/datasets/ranasabrii/chinook), a mock relational database for a digital music store. The dataset can also be found on Kaggle. The server in this repo loads the SQLite version of Chinook from the [Chinook database releases](https://github.com/lerocha/chinook-database/releases).

The server runs on your own machine and talks to an MCP client (Claude Desktop, Claude Code, or any other MCP-compatible app) over stdio. It lets the client ask questions about the data in plain English.

## Authors

Our group consists of:

- Ahsan Tebha [@atebha](https://github.com/atebha)
- Paul Stephenson [@paulstephenson1](https://github.com/paulstephenson1)
- Marco Matthews [@mamatthe](https://github.com/mamatthe)

# Usage

Complete the Installation steps below first.

## Tools

The server exposes three tools:

| Tool | What it does |
|---|---|
| `get_schema` | Describes every table, column, primary key and foreign key in the database. |
| `run_readonly_sql` | Runs a single read-only `SELECT` query and returns the rows as a text table. |
| `ask_data` | Takes a plain-English question, uses an LLM to write the SQL, runs it safely, and returns a short answer, the SQL that was used, and the data. |

Example questions for `ask_data`:

- "Which 5 artists have the most albums?"
- "What are the total sales by country?"
- "Which genre has the most tracks?"

## Check that it works

```bash
python scripts/smoke_test.py
```

This starts the server the way a real client would and calls each tool against the real database.

## Connect it to Claude Desktop

Add this to `~/Library/Application Support/Claude/claude_desktop_config.json` and restart the app. Use absolute paths:

```json
{
  "mcpServers": {
    "chinook": {
      "command": "/absolute/path/to/<repo-name>/tb/bin/python",
      "args": ["/absolute/path/to/<repo-name>/src/server.py"]
    }
  }
}
```

If you didn't store the key in the keychain, add an environment block to the same entry:

```json
"env": { "LLM_API_KEY": "your-key-here" }
```

## Connect it to Claude Code

```bash
claude mcp add chinook -- /absolute/path/to/<repo-name>/tb/bin/python /absolute/path/to/<repo-name>/src/server.py
```

## Then ask questions

In your client, ask something like "Which 5 artists have the most albums in the Chinook database?" The assistant can call `ask_data` directly, or use `get_schema` and `run_readonly_sql` to write its own SQL.

The first time the server reads your key, macOS may show a Keychain prompt. Choose **Always Allow**.

## How a question flows through

```
MCP client -> server.py -> ask.py -> Anthropic API writes SQL
                                  -> db.py validates and runs it (read-only)
                                  -> Anthropic API summarizes the rows
                         <- answer + SQL + data
```

## Safety

Because an LLM writes the SQL, every query is treated as untrusted:

- Only a single `SELECT` (or `WITH ... SELECT`) statement is accepted. Writes and admin commands are rejected before they run.
- The database is opened read-only, as a second layer of protection.
- Results are capped at 200 rows and queries time out after 5 seconds.
- If the model's SQL fails, it gets one retry with the error message. After that, a readable error is returned.
- Your API key is never stored in the code or the repository.

# Installation

These steps assume macOS or Linux. You need Python 3.10 or newer and git.

**1. Clone the repository and create a virtual environment**

```bash
git clone https://github.com/<your-username>/<repo-name>.git
cd <repo-name>
python3 -m venv tb
source tb/bin/activate
```

**2. Install the dependencies**

```bash
pip install -r requirements-dev.txt
```

Use `requirements.txt` instead if you only want to run the server and don't need the test tools.

**3. Get the database**

The server downloads the Chinook SQLite file into `data/chinook.sqlite` the first time it starts. To do it manually, download `Chinook_Sqlite.sqlite` from the [Chinook releases page](https://github.com/lerocha/chinook-database/releases) and save it as `data/chinook.sqlite`.

**4. Store your Anthropic API key**

`get_schema` and `run_readonly_sql` work without a key. `ask_data` needs one. Get a key from the [Anthropic Console](https://console.anthropic.com), then run:

```bash
python src/config.py setup
```

You'll be prompted for the key (what you type is hidden), and it's saved in your system keychain. To remove it later, run `python src/config.py delete`.

Alternatively, set the `LLM_API_KEY` environment variable, which takes priority over the keychain. This is the usual choice in a client config file.

## Configuration

| Setting | Default | How to change it |
|---|---|---|
| `LLM_API_KEY` | none (falls back to the keychain) | environment variable |
| `LLM_MODEL` | `claude-sonnet-5-5` | environment variable (model names change, so check Anthropic's docs) |
| `CHINOOK_DB_PATH` | `data/chinook.sqlite` | environment variable |
| Row cap, query timeout | 200 rows, 5 seconds | `src/config.py` |

Each `ask_data` call makes two model requests (one to write the SQL, one to summarize the result), plus a third if the first SQL fails.

## Running the tests

```bash
pytest -v
```

The suite (60 tests) needs no API key and no network: the model is mocked and the tests use a small temporary database. GitHub Actions runs the same suite on every push to `main` and every pull request.

# Tech Stack

| Area | Technology |
|---|---|
| Language | Python 3.10+ (developed on 3.14) |
| MCP server | [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) v2 (`MCPServer`, stdio transport) |
| Database | SQLite (Python's built-in `sqlite3`) with the [Chinook](https://github.com/lerocha/chinook-database) sample data |
| LLM | Anthropic API (`anthropic` SDK) |
| Secrets | `keyring` (macOS Keychain) or an environment variable |
| Testing | `pytest`, `pytest-asyncio` |
| CI | GitHub Actions |

## Project structure

```
.
├── src/
│   ├── server.py        # MCP server: registers the tools, runs over stdio
│   ├── config.py        # settings and API key handling
│   ├── db.py            # read-only SQLite access, SQL validation, schema text
│   ├── data.py          # downloads chinook.sqlite if it is missing
│   └── tools/
│       ├── schema.py    # get_schema logic
│       ├── query.py     # run_readonly_sql logic
│       ├── ask.py       # ask_data pipeline (question -> SQL -> answer)
│       └── llm.py       # Anthropic API wrapper
├── tests/
│   ├── conftest.py      # shared fixtures (small test database)
│   ├── unit/            # db, tools, data, llm, ask
│   └── integration/     # tools called through the MCP server object
├── scripts/
│   └── smoke_test.py    # end-to-end check against the real database
├── .github/workflows/ci.yml
├── requirements.txt
├── requirements-dev.txt
└── pyproject.toml
```

The tool logic in `src/tools/` has no MCP imports, so it can be tested without the protocol. `server.py` is only wiring.

## Roadmap

- `chart_data`: generate a chart (as an image) for a user-requested question.
- `evals/`: a question set with known answers to measure how often the generated SQL is correct, and to compare models.

## Credits

The Chinook sample database was created by Luis Rocha ([chinook-database](https://github.com/lerocha/chinook-database)); see that repository for its license.