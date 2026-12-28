"""Import only the original IntelliOps pilot. Default mode rolls back all rows."""
import csv
import io
import re
import sys
from datetime import date
from decimal import Decimal
from getpass import getpass
from check_database import DATABASE
from generate_sales import DATA, FIELDS, PRODUCTS
import psycopg
from psycopg.types.json import Jsonb

VERSION = "pilot_v1"


def catalogue(db):
    with (DATA / "products.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.reader(file))
    if rows[0] != ["product_id", "product_name", "category_name", "price_inr"] or rows[1:] != list(map(list, PRODUCTS)):
        raise ValueError("Expected original pilot products.csv")
    new = db.execute("INSERT INTO silver.catalogues(version_id) VALUES (%s) ON CONFLICT DO NOTHING RETURNING version_id", (VERSION,)).fetchone()
    if new:
        for code, name, category, _ in PRODUCTS:
            db.execute("INSERT INTO silver.categories(category_name) VALUES (%s) ON CONFLICT DO NOTHING", (category,))
            db.execute("""INSERT INTO silver.products SELECT %s,%s,category_id FROM silver.categories
                          WHERE category_name=%s ON CONFLICT DO NOTHING""", (code, name, category))
            db.execute("INSERT INTO silver.catalogue_products VALUES (%s,%s)", (VERSION, code))
    actual = db.execute("""SELECT product_id,product_name,category_name
        FROM silver.catalogue_products JOIN silver.products USING(product_id)
        JOIN silver.categories USING(category_id) WHERE version_id=%s""", (VERSION,))
    if set(actual) != {p[:3] for p in PRODUCTS}:
        raise ValueError("Catalogue conflicts with existing products")
    return {p[0] for p in PRODUCTS}


def run(db):
    codes = catalogue(db)
    raw = (DATA / "sales.csv").read_bytes()
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    if next(reader, None) != FIELDS:
        raise ValueError("Unexpected sales header")
    batch = db.execute("""INSERT INTO bronze.batches(filename,source_bytes,rule_version,version_id)
        VALUES ('sales.csv',%s,'pilot-1',%s) RETURNING batch_id""", (raw, VERSION)).fetchone()[0]
    orders = dict(db.execute("SELECT order_id,sale_date FROM silver.sales_orders"))
    seen = {(o,l):(p,q,v) for o,l,p,q,v in db.execute(
        "SELECT order_id,line_id,product_id,quantity,unit_price_inr FROM silver.sales_lines")}
    fresh, results, sales = [], [], []
    while True:
        line = reader.line_num + 1
        row = next(reader, None)
        if row is None:
            break
        if len(row) != len(FIELDS):
            raise ValueError(f"Unexpected field count on line {line}")
        order, item, day, product, qty, price = map(str.strip, row)
        # This loader is limited to the generated pilot format.
        if not order or not item or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
            raise ValueError(f"Unexpected identifier or date on line {line}")
        day = date.fromisoformat(day)
        errors = []
        if product not in codes:
            errors.append(dict(field="product_id", reason="Unknown product"))
        if not re.fullmatch(r"[0-9]+", qty) or not 1 <= int(qty) <= 2147483647:
            errors.append(dict(field="quantity", reason="Expected a positive integer"))
        if not re.fullmatch(r"[0-9]{1,12}([.][0-9]{1,2})?", price):
            errors.append(dict(field="unit_price_inr", reason="Invalid INR amount"))
        outcome = "rejected"
        if not errors:
            key = order, item
            values = product, int(qty), Decimal(price)
            if orders.get(order, day) != day or seen.get(key, values) != values:
                raise ValueError(f"Existing sale conflicts with line {line}")
            if key in seen:
                outcome = "duplicate"
            else:
                outcome = "accepted"
                if order not in orders:
                    orders[order] = day
                    fresh.append((order, day))
                seen[key] = values
                sales.append((*key, *values, batch, line, VERSION))
        results.append((batch, line, outcome, Jsonb(errors)))

    with db.cursor() as cur:
        cur.executemany("INSERT INTO silver.sales_orders(order_id,sale_date) VALUES (%s,%s)", fresh)
        cur.executemany("INSERT INTO bronze.row_results VALUES (%s,%s,%s,%s)", results)
        if sales:
            cur.executemany("""INSERT INTO silver.sales_lines
                (order_id,line_id,product_id,quantity,unit_price_inr,batch_id,source_line,version_id)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""", sales)
    db.execute("UPDATE bronze.batches SET status='completed' WHERE batch_id=%s", (batch,))
    summary = db.execute("""SELECT total_rows,accepted,rejected,duplicates,gross_sales_inr
        FROM gold.batch_sales WHERE batch_id=%s""", (batch,)).fetchone()
    print("Rows, accepted, rejected, duplicates, INR:", *summary)
    if summary not in [(10000,9800,150,50,Decimal("39745374.13")), (10000,0,150,9850,0)]:
        raise ValueError("Unexpected pilot totals. Check the source and existing sales.")
    return batch


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--commit"]) or not sys.stdin.isatty():
        sys.exit("Run from a terminal: import_sales.py [--commit]")
    password = getpass("PostgreSQL password for postgres on port 5433: ")
    if not password:
        sys.exit("Cancelled")
    try:
        with psycopg.connect(host="127.0.0.1", port=5433, dbname=DATABASE,
                             user="postgres", password=password, connect_timeout=5) as db:
            batch = run(db)
            if "--commit" in sys.argv:
                db.commit()
                print("Saved batch", batch)
            else:
                db.rollback()
                print("Preview only. No rows saved. Identity counters may advance.")
    except psycopg.Error as error:
        sys.exit(f"Database error {error.sqlstate}. Check connection and batch history before retrying.")
    except (ValueError, OSError, csv.Error) as error:
        sys.exit(f"Import cancelled: {error}")
