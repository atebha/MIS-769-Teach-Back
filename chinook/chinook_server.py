# chinook_server.py: an MCP server with sales tools. Any MCP app can use them.
# Data: the public Chinook sample database (a made-up online music store), github.com/lerocha/chinook-database.
# Same clients work unchanged: the Colab agent, Gemini CLI, Antigravity.
import sqlite3
from contextlib import closing
from pathlib import Path
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("chinook-sales-assistant", port=8000)    # port is only used in --http mode

# open the database READ-ONLY, so nothing the AI does can change the data
DB = f"file:{Path(__file__).with_name('chinook.db')}?mode=ro"


def run(sql, params=()):
    """Run one query on the read-only database. The ? values are filled in safely by sqlite3."""
    # closing() makes sure the connection is closed after each query ("with sqlite3.connect" alone doesn't)
    with closing(sqlite3.connect(DB, uri=True)) as con:
        return con.execute(sql, params).fetchall()


@mcp.tool()
def customer_lookup(customer_id: int) -> str:
    """Look up one customer: name, city, country, and their support rep.
    Use this first whenever a question gives a customer ID.

    Args:
        customer_id: The customer's ID number, like 5.
    """
    rows = run("""SELECT c.FirstName || ' ' || c.LastName, c.City, c.Country, e.FirstName || ' ' || e.LastName
                  FROM Customer c LEFT JOIN Employee e ON c.SupportRepId = e.EmployeeId
                  WHERE c.CustomerId = ?""", (customer_id,))
    if not rows:
        return f"No customer {customer_id}. Use needs_review."
    name, city, country, rep = rows[0]
    return f"Customer {customer_id}: {name}, {city}, {country}. Support rep: {rep}."


@mcp.tool()
def customer_spend(customer_id: int) -> str:
    """Total dollars one customer has spent, how many invoices, and their first and last purchase dates.
    Use this for any money question about a customer. Don't add up numbers yourself.

    Args:
        customer_id: The customer's ID number, like 5.
    """
    count, total, first, last = run("""SELECT COUNT(*), ROUND(SUM(Total), 2), MIN(InvoiceDate), MAX(InvoiceDate)
                                       FROM Invoice WHERE CustomerId = ?""", (customer_id,))[0]
    if count == 0:
        return f"No invoices for customer {customer_id}. Use needs_review."
    return (f"Customer {customer_id} spent ${total:.2f} over {count} invoices "
            f"(first {first[:10]}, last {last[:10]}).")


@mcp.tool()
def top_genres(country: str, limit: int = 3) -> str:
    """Best-selling music genres in one country, ranked by sales dollars.

    Args:
        country: Billing country in English, like "Brazil" or "USA".
        limit: How many genres to return (default 3).
    """
    rows = run("""SELECT g.Name, ROUND(SUM(il.UnitPrice * il.Quantity), 2) AS sales
                  FROM Invoice i
                  JOIN InvoiceLine il ON il.InvoiceId = i.InvoiceId
                  JOIN Track t ON t.TrackId = il.TrackId
                  JOIN Genre g ON g.GenreId = t.GenreId
                  WHERE i.BillingCountry = ? COLLATE NOCASE
                  GROUP BY g.Name ORDER BY sales DESC, g.Name LIMIT ?""", (country, limit))
    if not rows:
        return f"No sales found for '{country}'. Check the spelling, or use needs_review."
    return f"Top genres in {country}: " + "; ".join(f"{i}. {name} ${sales:.2f}" for i, (name, sales) in enumerate(rows, 1))


# ---- flexible tools: the AI writes its own SQL (can answer anything, but nobody checked its query) ----

@mcp.tool()
def list_tables() -> str:
    """List every table in the store database with its column names. Call this before run_sql
    so you use real table and column names."""
    tables = [name for (name,) in run("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
    lines = []
    for table in tables:
        columns = [col[1] for col in run(f'PRAGMA table_info("{table}")')]   # col[1] is the column name
        lines.append(f"{table}({', '.join(columns)})")
    return "\n".join(lines)


@mcp.tool()
def run_sql(query: str) -> str:
    """Run one read-only SELECT query on the store database and return up to 50 rows.
    Use list_tables first to see the table and column names.

    Args:
        query: One SQLite SELECT statement.
    """
    if not query.strip().lower().startswith(("select", "with")):
        return "Only SELECT queries are allowed."
    try:
        rows = run(query)
    except sqlite3.Error as e:
        return f"SQL error: {e}"            # send the error back so the AI can fix its query
    if not rows:
        return "The query returned no rows."
    shown = "\n".join(" | ".join(str(value) for value in row) for row in rows[:50])
    return shown + (f"\n... ({len(rows)} rows, showing 50)" if len(rows) > 50 else "")


@mcp.tool()
def needs_review(reason: str) -> str:
    """Send the question to a store staff member instead of answering it. Use this for refunds, discounts,
    changing or cancelling an order, or anything the other tools can't answer.

    Args:
        reason: One sentence saying why a person needs to look at this.
    """
    return f"FLAGGED FOR STAFF REVIEW: {reason}"


# ---- the other two MCP building blocks (tools are the AI's choice; these two are not) ----

@mcp.resource("store://countries")
def countries() -> str:
    """Every billing country in the data, with its sales total. A resource is read-only data the APP
    (or the person using it) chooses to load, instead of a tool the AI decides to call."""
    rows = run("SELECT BillingCountry, ROUND(SUM(Total), 2) FROM Invoice GROUP BY BillingCountry ORDER BY 2 DESC")
    return "\n".join(f"{country}: ${total:.2f}" for country, total in rows)


@mcp.prompt()
def customer_summary(customer_id: int) -> str:
    """A ready-made request the USER picks from a menu, like a saved template."""
    return (f"Look up customer {customer_id} with customer_lookup, then get their spending with customer_spend, "
            "then the top 3 genres in their country with top_genres. Summarize in one short paragraph.")


if __name__ == "__main__":
    # "python chinook_server.py --http" = small local web server (what we use in Colab)
    # "python chinook_server.py"        = stdio (what desktop apps like Gemini CLI use)
    import sys
    mcp.run(transport="streamable-http" if "--http" in sys.argv else "stdio")
