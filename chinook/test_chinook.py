"""Check the Chinook tools against answers worked out by hand with plain sqlite3 queries.
No AI, no API key.

Run:  python test_chinook.py
Exit code 0 = all passed, 1 = something failed.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chinook_server import (countries, customer_lookup, customer_spend, customer_summary, list_tables,  # noqa: E402
                            run, run_sql, top_genres)


def try_to_delete():
    # the server opens the database read-only, so this must fail
    try:
        run("DELETE FROM Invoice")
        return "DELETE worked (bad!)"
    except Exception as e:
        return f"blocked: {e}"


# (what we call, text the answer must contain, how we got it by hand)
checks = [
    (lambda: customer_lookup(5), "Prague, Czech Republic. Support rep: Margaret Park", "Customer row 5, SupportRepId 4 = Margaret Park"),
    (lambda: customer_lookup(999), "No customer 999", "there are only 59 customers"),
    (lambda: customer_spend(5), "$40.62 over 7 invoices", "sum(Total) where CustomerId=5"),
    (lambda: customer_spend(6), "$49.62 over 7 invoices", "sum(Total) where CustomerId=6"),
    (lambda: top_genres("Brazil"), "1. Rock $80.19; 2. Latin $52.47; 3. Metal $14.85", "invoice lines x track genre, Brazil"),
    (lambda: top_genres("brazil"), "1. Rock $80.19", "lowercase country still matches (COLLATE NOCASE)"),
    (lambda: top_genres("USA", 1), "1. Rock $155.43", "same query for USA, top 1"),
    (lambda: top_genres("Atlantis"), "No sales found", "not a country in the data"),
    (lambda: countries(), "USA: $523.06\nCanada: $303.96", "sum(Total) grouped by BillingCountry, biggest first"),
    (lambda: customer_summary(5), "customer 5", "the prompt fills in the customer ID"),
    (lambda: try_to_delete(), "readonly", "read-only mode stops any change to the data"),
    # the flexible tools
    (lambda: list_tables(), "Invoice(InvoiceId, CustomerId, InvoiceDate", "Invoice table and its first columns"),
    (lambda: run_sql("SELECT ROUND(SUM(Total), 2) FROM Invoice WHERE CustomerId = 5"), "40.62", "same as customer_spend(5)"),
    (lambda: run_sql("DELETE FROM Invoice"), "Only SELECT", "run_sql refuses anything but SELECT"),
    (lambda: run_sql("SELECT * FROM Nope"), "SQL error: no such table", "a bad query sends the error back"),
]

passed = 0
for call, expected, how in checks:
    result = call()
    ok = expected in result
    passed += ok
    print("PASS" if ok else "FAIL", "|", result[:120], f"   (by hand: {how})")

print(f"\n{passed}/{len(checks)} tool checks passed")
sys.exit(0 if passed == len(checks) else 1)
