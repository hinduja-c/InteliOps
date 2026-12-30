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

Start with the [requirements](docs/IntelliOps_PRD_v1.0.md), [architecture](docs/IntelliOps_System_Architecture_v1.0.md) and [database design](docs/IntelliOps_Database_Design_v1.0.md). The [study guides](docs/) cover SQL, Python, ETL and the retail import. The local FastAPI backend is available below. The Streamlit sales dashboard is available below. Power BI and AI features are planned.

## Local FastAPI sales backend

After saving the retail snapshot, run [006_reporting_views.sql](database/006_reporting_views.sql) in pgAdmin. From the project root, with the requirements installed, run the following in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m backend.main
```

Enter your local PostgreSQL password in the hidden prompt. Keep this terminal open. The API uses read-only sessions on port 5433 and serves only on 127.0.0.1:8000. It has no application authentication. Keep it local. Stop it with Ctrl+C.

- [Interactive docs](http://127.0.0.1:8000/docs) let you try the endpoints.
- [Health](http://127.0.0.1:8000/health) checks reporting view access. A 503 can indicate a missing view, wrong password or stopped database.
- [Summary](http://127.0.0.1:8000/api/v1/sales/summary) divides total gross sales by the number of orders.
- [Monthly results](http://127.0.0.1:8000/api/v1/sales/monthly?year=2025) include year-to-date sales and percentage changes.

Both sales endpoints accept an optional year from 2023 through 2025. Omit it for all 36 months. Decimal amounts and percentages are JSON strings to preserve precision. Missing comparisons are null.

To verify the original snapshot, run this in a second PowerShell terminal from the project root.

```powershell
.\.venv\Scripts\python.exe -m backend.check_api
```

## Streamlit retail workspace

Keep the API terminal running. In another terminal at the project root run

```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

Open [IntelliOps](http://127.0.0.1:8501). Expand the sidebar to navigate and choose a reporting period. Restart the API after backend changes.

- Executive Overview compares gross sales and recorded expenses, ranks products and stores, and highlights late deliveries and zero stock. Growth compares the latest selected year with its predecessor. Inventory always reflects the December 2025 snapshot.
- Sales Analytics shows monthly trends, order values and growth with a CSV download.
- Product Analytics ranks by gross sales or units. The category filter affects product rankings, totals and Excel/CSV downloads. Category comparison always shows the ten leading categories across the business. Revenue share uses all sales in the chosen period.

The [overview](http://127.0.0.1:8000/api/v1/overview) and [products](http://127.0.0.1:8000/api/v1/products) routes accept the same optional year as sales. Product and store metrics are calculated for the selected period. The local API needs access to retail_v2 and retail_reports. The frontend needs no database password.

Run the following against the running backend to verify the workspace.

```powershell
.\.venv\Scripts\python.exe frontend/check_ui.py
```

## Operational analytics

The sidebar also offers four read-only reports. Each detail table supports filtered CSV downloads. All examples use synthetic data.

| Page | Endpoint | How to interpret it |
| --- | --- | --- |
| Customer Analytics | /api/v1/customers | RFM scores rank recency, order frequency and gross spending among buyers in the selected period. Recency uses 31 December of the final year. Inactivity starts after 180 days. |
| Supplier Performance | /api/v1/suppliers | Each purchase order counts once, by placement year. A delivery is late if received after the due date. The minimum volume slider filters the charts and table. |
| Inventory Management | /api/v1/inventory | Read-only stock balances at 31 December 2025. Each row is a store and product pair. Zero and low stock are separate. The default low range is 1 to 5 units. |
| Expense Analytics | /api/v1/expenses | Spending above the third quartile plus 1.5 times the interquartile range is flagged for review. Thresholds are calculated by type across all stores in the selected period. |

The year parameter accepts 2023, 2024 or 2025 except for inventory. Omit it for the full period. With the API running, execute the following in PowerShell to verify totals and page filters.

```powershell
.\.venv\Scripts\python.exe frontend/check_operations.py
```

## React workspace

Keep FastAPI running on 127.0.0.1:8000. From a second PowerShell terminal at the repository root run the following. Run npm ci only for a fresh install or after dependency changes.

```powershell
cd web
npm.cmd ci
npm.cmd run dev
```

Open [IntelliOps React](http://127.0.0.1:5173). Vite forwards /api requests to the local backend. The dashboard and six reports use synthetic retail data. Tables support sorting, search and CSV downloads. Inventory always uses the December 2025 snapshot. Streamlit remains available independently for the original detailed charts, filters and Excel export.

Run npm.cmd run build in web to check TypeScript and build dist. Production hosting needs a reverse proxy for /api and access controls before public use.
