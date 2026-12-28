"""One-time retail_v2 snapshot. Preview by default. Never replaces a snapshot."""
import argparse
from getpass import getpass
from hashlib import sha256
from pathlib import Path
import sys

from check_database import DATABASE  # also locates the Windows PostgreSQL client
from generate_retail_data import OUT, COUNTS
import psycopg
from psycopg import sql

DDL = Path(__file__).resolve().parents[1] / "database" / "004_retail_schema.sql"
ANNUAL = [(2023, 86363996), (2024, 96771244), (2025, 109357456)]


def check_totals(db):
    for name, expected in COUNTS.items():
        query = sql.SQL("SELECT count(*) FROM retail_v2.{}").format(sql.Identifier(name))
        if db.execute(query).fetchone()[0] != expected:
            raise ValueError(f"Unexpected row count in {name}")
    annual = db.execute("""
        SELECT extract(year FROM month_start)::int, sum(gross_inr)
        FROM retail_v2.monthly_sales GROUP BY 1 ORDER BY 1
    """).fetchall()
    metrics = db.execute("""
        SELECT count(*), sum(orders), sum(sales_lines),
          (SELECT count(*) FROM retail_v2.purchase_orders WHERE received_on>due_on),
          (SELECT count(*) FROM retail_v2.inventory WHERE on_hand=0)
        FROM retail_v2.monthly_sales
    """).fetchone()
    if annual != ANNUAL or metrics != (36, 50000, 150000, 2015, 113):
        raise ValueError("Snapshot differs from the original retail_v2 benchmarks")
    for year, gross in annual:
        print(f"{year}: INR {gross:,.2f}")
    print("PASS: 11 files, 233630 records, 36 months, INR 292492696.00")


def load(db, folder=OUT, ddl=DDL):
    if db.execute("SELECT current_database()").fetchone()[0] != DATABASE:
        raise ValueError("Wrong database")
    db.execute("SET LOCAL lock_timeout='5s'")
    db.execute("SELECT pg_advisory_xact_lock(20251231,2)")
    files = {name: (folder / f"{name}.csv").read_bytes() for name in COUNTS}
    if db.execute("SELECT to_regnamespace('retail_v2') IS NOT NULL").fetchone()[0]:
        saved = dict(db.execute("SELECT filename,checksum FROM retail_v2.sources"))
        if saved != {n+".csv": sha256(raw).hexdigest() for n, raw in files.items()}:
            raise ValueError("Different snapshot already exists. No replacement permitted.")
        check_totals(db)
        return False

    db.execute(ddl.read_text(encoding="utf-8-sig"))
    for name, raw in files.items():
        print("Loading", name, flush=True)
        statement = sql.SQL("""COPY retail_v2.{} FROM STDIN
            WITH (FORMAT CSV, HEADER MATCH, ENCODING 'UTF8')""").format(sql.Identifier(name))
        with db.cursor() as cur, cur.copy(statement) as stream:
            stream.write(raw)
        db.execute("""INSERT INTO retail_v2.sources(filename,contents,row_count)
                      VALUES (%s,%s,%s)""", (name+".csv", raw, COUNTS[name]))
    check_totals(db)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", action="store_true", help="Save the verified snapshot")
    args = parser.parse_args()
    if not sys.stdin.isatty():
        sys.exit("Run in the VS Code terminal for a private password prompt.")
    password = getpass("PostgreSQL password for postgres on port 5433: ")
    if not password:
        sys.exit("Cancelled")
    with psycopg.connect(dbname=DATABASE, host="127.0.0.1", port=5433,
                          user="postgres", password=password, connect_timeout=5) as db:
        created = load(db)
        if not created:
            db.rollback()
            print("Already loaded. Sources and totals verified. No changes.")
        elif args.commit:
            db.commit()
            print("Saved retail_v2.")
        else:
            db.rollback()
            print("Preview complete. No schema or rows saved.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, psycopg.Error) as exc:
        sys.exit(f"Import stopped: {str(exc).splitlines()[0]}. Check schema status before retrying.")
