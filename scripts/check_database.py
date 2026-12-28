"""Read-only connection and schema check for the IntelliOps pilot."""
import os
import sys
from getpass import getpass
from pathlib import Path

# Let Psycopg find the local PostgreSQL client DLL for this process only.
bin_dir = Path(r"C:\Program Files\PostgreSQL\19\bin")
if os.name == "nt" and (bin_dir / "libpq.dll").exists():
    os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ["PATH"]

from sqlalchemy import URL, create_engine, text
from sqlalchemy.exc import OperationalError, SQLAlchemyError

DATABASE = "inteliops_database"
EXPECTED = {
    "bronze": "batches row_results",
    "silver": ("categories products catalogues catalogue_products customers stores "
               "sales_orders sales_lines inventory suppliers purchase_orders "
               "purchase_order_items expenses"),
    "gold": "batch_sales monthly_revenue",
}


def check(password, user="postgres", port=5433):
    url = URL.create("postgresql+psycopg", username=user, password=password,
                     host="127.0.0.1", port=port, database=DATABASE)
    engine = create_engine(url, connect_args={
        "connect_timeout": 5,
        "options": "-c default_transaction_read_only=on -c statement_timeout=5000",
    })
    try:
        with engine.connect() as conn:
            database, role, actual_port, version, readonly = conn.execute(text(
                "SELECT current_database(), current_user, inet_server_port(), "
                "current_setting('server_version'), current_setting('transaction_read_only')"
            )).one()
            print(f"Connected to {database} as {role}, PostgreSQL {version}, port {actual_port}")
            if database != DATABASE or actual_port != port or readonly != "on":
                print("Unexpected connection settings. Stopping.")
                return 1

            objects = {(s, n): t for s, n, t in conn.execute(text("""
                SELECT table_schema, table_name, table_type
                FROM information_schema.tables
                WHERE table_schema IN ('bronze', 'silver', 'gold')
            """))}
            for schema, names in EXPECTED.items():
                kind = "VIEW" if schema == "gold" else "BASE TABLE"
                missing = [n for n in names.split() if objects.get((schema, n)) != kind]
                print(schema, "missing, inaccessible or wrong type: " + ", ".join(missing)
                      if missing else f"OK ({len(names.split())})")
            if any(objects.get((s, n)) != ("VIEW" if s == "gold" else "BASE TABLE")
                   for s, names in EXPECTED.items() for n in names.split()):
                return 1
            batches = conn.scalar(text("SELECT count(*) FROM gold.batch_sales"))
            print(f"PASS: 15 tables and 2 views visible. Completed batches: {batches}")
            return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    if not sys.stdin.isatty():
        sys.exit("Run in an interactive VS Code terminal for a private password prompt.")
    try:
        secret = getpass("PostgreSQL password for postgres on port 5433: ")
        if not secret:
            sys.exit("No password entered. Check cancelled.")
        sys.exit(check(secret))
    except OperationalError:
        sys.exit("Connection failed. Check the PostgreSQL 19 service, port 5433, database and password.")
    except SQLAlchemyError:
        sys.exit("Query failed. Check database permissions and the Gold views in pgAdmin.")
    except (KeyboardInterrupt, EOFError):
        sys.exit("Check cancelled.")
