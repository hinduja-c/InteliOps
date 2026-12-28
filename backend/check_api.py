"""Read-only integration checks for a running local API."""
from decimal import Decimal
import httpx


def check(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200
    path = "/api/v1/sales/"
    summary = client.get(path + "summary").json()
    print(summary)
    assert (summary["months"], summary["orders"], summary["sales_lines"]) == (36, 50000, 150000)
    assert Decimal(summary["gross_inr"]) == 292492696
    assert Decimal(summary["avg_order_inr"]) == Decimal("5849.85")
    for year, total in [(2023, 86363996), (2024, 96771244), (2025, 109357456)]:
        rows = client.get(path + f"monthly?year={year}").json()
        assert len(rows) == 12 and rows[0]["month_start"] == f"{year}-01-01"
        assert sum(Decimal(r["gross_inr"]) for r in rows) == total
        assert Decimal(client.get(path + f"summary?year={year}").json()["gross_inr"]) == total
        assert (rows[0]["yoy_pct"] is None) == (year == 2023)
    assert client.get(path + "monthly?year=2026").status_code == 422
    for query in ["", "?year=2023", "?year=2024", "?year=2025"]:
        overview = client.get("/api/v1/overview" + query).raise_for_status().json()
        products = client.get("/api/v1/products" + query).raise_for_status().json()
        assert len(products) == 500 and len(overview["top_stores"]) == 5
        assert sum(p["gross_inr"] for p in products) == sum(m["sales"] for m in overview["months"])
        assert overview["stockouts"] == 113
    print("PASS: product and executive totals")
    print("PASS: health, docs, summary, annual filters, growth and invalid year")


if __name__ == "__main__":
    with httpx.Client(base_url="http://127.0.0.1:8000", timeout=15, trust_env=False) as client:
        check(client)
