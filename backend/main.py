"""Local sales API. Start from the project root with python -m backend.main."""
from datetime import date
from decimal import Decimal
from getpass import getpass
import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
import uvicorn

bin_dir = Path(r"C:\Program Files\PostgreSQL\19\bin")
if bin_dir.is_dir():
    os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ["PATH"]

import psycopg
from psycopg.rows import dict_row


class Totals(BaseModel):
    orders: int
    sales_lines: int
    units: int
    gross_inr: Decimal
    avg_order_inr: Decimal | None


class Summary(Totals):
    months: int


class Month(Totals):
    month_start: date
    mom_pct: Decimal | None
    yoy_pct: Decimal | None
    ytd_inr: Decimal


Year = Annotated[int | None, Query(ge=2023, le=2025, description="Omit for the full snapshot")]


def create_app(connect):
    app = FastAPI(title="IntelliOps Sales API", version="1.0.0")

    def read(statement, year):
        try:
            with connect() as db, db.cursor(row_factory=dict_row) as cur:
                cur.execute(statement, {"year": year})
                return cur.fetchall()
        except psycopg.Error:
            raise HTTPException(503, "Check PostgreSQL access and the retail_reports views.") from None

    @app.get("/health")
    def health():
        read("SELECT month_start FROM retail_reports.sales_trends LIMIT 1", None)
        return {"status": "ok"}

    @app.get("/api/v1/sales/summary")
    def summary(year: Year = None) -> Summary:
        """Gross sales and average order value over the chosen period."""
        rows = read("""
            SELECT count(*) AS months, coalesce(sum(orders),0) AS orders,
                   coalesce(sum(sales_lines),0) AS sales_lines, coalesce(sum(units),0) AS units,
                   coalesce(sum(gross_inr),0) AS gross_inr,
                   round(sum(gross_inr)/nullif(sum(orders),0),2) AS avg_order_inr
            FROM retail_reports.sales_trends
            WHERE %(year)s::int IS NULL OR extract(year FROM month_start) = %(year)s
        """, year)
        return Summary(**rows[0])

    @app.get("/api/v1/sales/monthly")
    def monthly(year: Year = None) -> list[Month]:
        """Monthly sales with growth percentages calculated before filtering."""
        return read("""
            SELECT month_start, orders, sales_lines, units, gross_inr, avg_order_inr,
                   mom_pct, yoy_pct, ytd_inr
            FROM retail_reports.sales_trends
            WHERE %(year)s::int IS NULL OR extract(year FROM month_start) = %(year)s
            ORDER BY month_start
        """, year)

    return app


def connection(password, user="postgres", port=5433):
    return psycopg.connect(host="127.0.0.1", port=port, dbname="inteliops_database",
                           user=user, password=password, connect_timeout=5,
                           options="-c default_transaction_read_only=on -c statement_timeout=10000")


if __name__ == "__main__":
    import sys
    if not sys.stdin.isatty():
        sys.exit("Use an interactive terminal for the password prompt.")
    password = getpass("PostgreSQL password for postgres on port 5433: ")
    if not password:
        sys.exit("Cancelled")
    uvicorn.run(create_app(lambda: connection(password)), host="127.0.0.1", port=8000)
