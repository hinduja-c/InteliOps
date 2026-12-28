"""Generate a deterministic IntelliOps sales fixture and verify it from disk."""
import csv
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from random import Random

DATA = Path(__file__).resolve().parents[1] / "data" / "pilot_v1"
FIELDS = ["order_id", "line_id", "sale_date", "product_id", "quantity", "unit_price_inr"]
PRODUCTS = [
    ("P01", "Wireless mouse", "Electronics", "450.00"),
    ("P02", "USB cable", "Electronics", "200.00"),
    ("P03", "Keyboard", "Electronics", "950.50"),
    ("P04", "Office chair", "Furniture", "4250.00"),
    ("P05", "Desk lamp", "Lighting", "799.99"),
]


def save(name, header, rows):
    with (DATA / name).open("x", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(header)
        writer.writerows(rows)


def generate():
    rng = Random(42)
    rows = []
    for i in range(9800):
        order = i // 2
        day = date(2025, 1, 1) + timedelta(days=order % 365)
        code, _, _, price = rng.choice(PRODUCTS)
        rows.append([f"SO{order+1:05}", "AB"[i % 2], day.isoformat(),
                     code, rng.randint(1, 5), price])
    # Each deliberately invalid row has a new order ID and one problem.
    for i in range(150):
        row = [f"BAD{i:03}", "A", "2025-01-01", "P01", 1, "450.00"]
        field, value = [(3, "X99"), (4, 0), (5, "-1.00")][i % 3]
        row[field] = value
        rows.append(row)
    rows.extend(rows[:50])
    rng.shuffle(rows)
    DATA.mkdir(parents=True, exist_ok=False)
    save("products.csv", ["product_id", "product_name", "category_name", "price_inr"], PRODUCTS)
    save("sales.csv", FIELDS, rows)


def verify():
    # Check the known fixture cases. The production importer will validate more rules.
    with (DATA / "products.csv").open(encoding="utf-8") as file:
        codes = {p["product_id"] for p in csv.DictReader(file)}
    seen = {}
    counts = Counter()
    gross = Decimal("0.00")
    with (DATA / "sales.csv").open(encoding="utf-8") as file:
        for row in csv.DictReader(file):
            key = row["order_id"], row["line_id"]
            qty = int(row["quantity"])
            price = Decimal(row["unit_price_inr"])
            if row["product_id"] not in codes or qty <= 0 or price < 0:
                counts["rejected"] += 1
            elif key in seen:
                if seen[key] != row:
                    raise ValueError(f"Unexpected conflict at {key}")
                counts["duplicates"] += 1
            else:
                seen[key] = row
                counts["accepted"] += 1
                gross += qty * price
    if counts != {"accepted": 9800, "rejected": 150, "duplicates": 50}:
        raise ValueError(counts)
    print("Verified", counts.total(), "rows", dict(counts), "INR", gross)


if __name__ == "__main__":
    if not DATA.exists():
        generate()
    verify()
