# Chinook Sales MCP Server

An MCP server with sales tools, connected to an AI agent. The data is the public
[Chinook sample database](https://github.com/lerocha/chinook-database): a made-up online music store
with customers, invoices, tracks, and genres. No real people.

This is a core version made to show the MCP pattern. It's adapted from a fuller version on a
scholarship example and doesn't yet have the teach-back write-up parts (what MCP is, why it matters, etc.).

## Files

| File | What it is |
|---|---|
| `chinook_server.py` | the MCP server: 6 tools, 1 resource, 1 prompt |
| `test_chinook.py` | checks every tool against answers from separate SQL queries (no AI, no API key) |
| `MCP_Chinook_Sales_Assistant.ipynb` | Colab notebook: builds the server, tests it, connects two Gemini agents, asks 5 questions |

## What the server offers

| | Name | What it does |
|---|---|---|
| Trusted tool | `customer_lookup` | name, city, country, and support rep for one customer |
| Trusted tool | `customer_spend` | total spent, number of invoices, first and last purchase |
| Trusted tool | `top_genres` | best-selling genres in one country, by sales dollars |
| Flexible tool | `list_tables` | every table and its columns |
| Flexible tool | `run_sql` | runs one SELECT query the AI writes (up to 50 rows back) |
| Tool | `needs_review` | hands refunds, discounts, and order changes to a person |
| Resource | `store://countries` | sales total for every country |
| Prompt | `customer_summary` | a ready-made "summarize this customer" request |

Two kinds of tools:
- **Trusted tools** run one fixed query we wrote and checked; the AI only fills in the values
  (a customer ID or a country). Same question, same number, every time.
- **Flexible tools** let the AI write its own SQL, so a manager can ask anything. The trade-off: nobody
  checked that query, so the SQL has to be read each time. The notebook asks the same question both ways.

Either way, the database opens **read-only** and `run_sql` only accepts SELECT, so nothing the AI does can
change the data.

## Run it in Colab

1. Upload `MCP_Chinook_Sales_Assistant.ipynb` to Colab.
2. Add your Gemini API key (free at aistudio.google.com) as a Colab secret named `GEMINI_API_KEY`.
3. Runtime → Run all. The notebook downloads the database and writes the server file itself.

Expected answers: customer 5 spent **$40.62** over 7 invoices; the top genres in their country
(Czech Republic) are **Rock, TV Shows, Drama**; a refund question goes to `needs_review`. With the flexible
tools, Jane Peacock's customers spent the most (**$833.04**).

## Run it on a laptop

```bash
python -m venv .venv
.venv/bin/pip install "mcp[cli]>=1.28,<2"
curl -L -o chinook.db https://github.com/lerocha/chinook-database/releases/download/v1.4.5/Chinook_Sqlite.sqlite
.venv/bin/python test_chinook.py
```

`chinook.db` has to be in the same folder as `chinook_server.py`. It's in `.gitignore`, so download it yourself.

Use `mcp<2`: version 2 renamed the `FastMCP` class this server uses.

**Gemini CLI:**
```bash
gemini mcp add -s user chinook "<full path to .venv/bin/python>" "<full path to chinook_server.py>"
```

**Antigravity:** add this under `mcpServers` in `~/.gemini/config/mcp_config.json`:
```json
"chinook": {
  "command": "<full path to .venv/bin/python>",
  "args": ["<full path to chinook_server.py>"]
}
```

Then ask "How much has customer 5 spent?" and check for $40.62.

## Note for editing

The notebook has its own copy of the server in its `%%writefile` cell. If you change
`chinook_server.py`, paste the same change into that cell.

## AI acknowledgment

Built with help from Claude (Anthropic). The tool answers were compared to separate SQL queries,
but this version hasn't been reviewed as closely as the scholarship version, since it was made to show the MCP pattern.
