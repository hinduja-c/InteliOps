# IntelliOps

A retail analytics project built with Python and PostgreSQL. Generate synthetic sales, validate source records, load related tables and compare monthly sales in SQL.

## Two datasets

| Dataset | Scope | Database objects |
| --- | --- | --- |
| Sales pilot | 10,000 input lines including 150 invalid and 50 duplicate rows | bronze, silver and gold |
| Retail v2 | 233,630 records across 11 CSV files, 2023?2025 | retail_v2 |

Both datasets include 2025. Keep their results separate. The larger simulation includes stock snapshots, purchasing and expenses. It does not track historical inventory movements.

## Local setup

Tested on Windows with Python 3.15 and PostgreSQL 19. From the repository root in PowerShell run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/generate_sales.py
.\.venv\Scripts\python.exe scripts/generate_retail_data.py
```

The generated files stay under data/ and are excluded from Git. Running the generators again verifies the existing files. The database scripts expect the local database `inteliops_database` on port 5433 and prompt for the postgres password in the terminal. Use a dedicated local learning database.

## Sales pilot

Create the empty database in pgAdmin. Connect to it and run [001_schema.sql](database/001_schema.sql) once. Run [002_check.sql](database/002_check.sql) on the fresh schema to check constraints with temporary rows. The test rolls back.

```powershell
.\.venv\Scripts\python.exe scripts/check_database.py
.\.venv\Scripts\python.exe scripts/import_sales.py
```

The import previews changes and rolls back. After verifying the preview, repeat the import command with `--commit` to save. Run [sales analytics](database/003_sales_analytics.sql) in pgAdmin to reconcile the twelve monthly totals.

## Retail snapshot

```powershell
.\.venv\Scripts\python.exe scripts/import_retail.py
```

The importer runs 004_retail_schema.sql automatically. Do not run the schema file separately. Expect 36 months and INR 292,492,696 gross sales. Append `--commit` to the command to save after a successful preview. Verify with [retail checks](database/005_retail_checks.sql). A repeated load verifies the existing snapshot and skips insertion.

## Documentation

Start with the [requirements](docs/IntelliOps_PRD_v1.0.md), [architecture](docs/IntelliOps_System_Architecture_v1.0.md) and [database design](docs/IntelliOps_Database_Design_v1.0.md). The [study guides](docs/) cover SQL, Python, ETL and the retail import. Dashboards and AI features are planned.
