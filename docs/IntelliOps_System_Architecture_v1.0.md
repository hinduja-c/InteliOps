# IntelliOps System Architecture

Version 1.0   /   Proposed design   /   21 December 2026

## 1. How a sales file becomes a report

An analyst uploads a sales CSV and gets a batch ID, a summary and a list of errors to correct. The pilot runs on one computer. Two Python applications share the work, and only the backend connects to PostgreSQL.

```text
Analyst in a browser

↕  Select a CSV or review a batch

Streamlit  —  upload form and results

↕  HTTP requests and responses

FastAPI  —  batch operations and downloads

↕  Local Python function calls

Import service  —  parsing, validation and queries

↕  SQL reads and writes

PostgreSQL  —  source files, sales and reports

```

## 2. Why separate the components?

Streamlit handles the screen. It submits a file only when the analyst clicks Import. Changing a filter or refreshing a result must never resubmit the file.

FastAPI provides the application programming interface (API). It translates requests into operations, so a future client can use the same import rules without rebuilding them.

The import service uses Python and pandas to read rows as text before converting dates and amounts. It owns the validation rules. PostgreSQL enforces uniqueness and saves related changes together.

The pilot uses one backend process and one import at a time. This keeps the order of submissions clear and avoids running a separate queue while we measure actual processing time.

## 3. What the interface sends and receives

An endpoint is a named operation that a client can request. POST starts work. GET retrieves information without changing a sale. These proposed routes share the prefix /api/v1.
- POST /batches — Send the CSV as a file. After saving the source, return HTTP 202 with the batch ID and processing status. Start the import in the backend after sending the response.
- GET /batches — List recent uploads with ID, filename, receipt time and status. This lets the analyst recover a result after closing the browser.
- GET /batches/{id} — Return status and, on completion, counts and gross sales. A failed batch includes the reason and a suggested action. An unknown ID returns HTTP 404.
- GET /batches/{id}/exceptions — Download one CSV row per rejected record with row number, fields and reasons. Return only the header when no rows failed. Return HTTP 409 until the batch completes.

## 4. What happens after upload
- Receive — Save the original bytes, checksum, filename, receipt time, rule version and catalogue version under a new batch ID. If storage fails, report the failure immediately.
- Inspect — Decode UTF-8 and check the CSV structure and header. If the file cannot be parsed reliably, fail the batch and identify the problem. A missing sale_date column is a file error.
- Classify — Process rows in source order. A blank date in an otherwise readable row rejects that row. Other valid rows can still contribute to sales.
- Publish — Save all row outcomes, accepted lines and the completed status in one database transaction. Streamlit checks status every two seconds and stops when the batch completes or fails.

If the analyst submits another file while the importer is busy, return HTTP 409 and show the active batch ID. The analyst can review that batch before submitting again.

## 5. How PostgreSQL organises the data

Bronze, Silver and Gold are three named areas in one database. Each answers a different question about the same sale.

```text
Bronze  —  What did the analyst submit?

↓  Parse the file and record each decision

Silver  —  Which sales lines can we count?

↓  Multiply quantity by price and sum accepted lines

Gold  —  What gross sales can we report?

```
- Bronze — Keep the file unchanged in bronze.batches. Store each row’s starting line number, outcome and reasons in bronze.row_results. Use the batch ID and line number together to locate the source.
- Silver — Store one typed record per accepted line in silver.sales_lines. Link each record to its source row. Keep versioned product codes in silver.products so analysts can explain past validation decisions.
- Gold — Define gold.batch_sales as a SQL view, a saved query that reads completed batches. Sum accepted quantities multiplied by their unit prices. Show INR 0.00 for a completed batch with no accepted lines.

## 6. How the importer prevents double counting

Read order_id, line_id and product_id as text to preserve leading zeros. Trim surrounding spaces. Require a real ISO calendar date, a known product, a positive whole quantity and a nonnegative INR price with at most two decimal places. Use decimal arithmetic throughout.

For a valid row, look up the order and line IDs together. A new pair is accepted. For an existing pair, compare product, date, quantity and price after conversion. An exact match is a duplicate. Any difference is a conflict and the importer rejects the incoming row.

A unique database constraint on the pair protects the rule across uploads. The file checksum identifies repeated content, but every submission still receives its own batch and row counts.

## 7. Worked example from the sales pilot

Batch B101 contains three rows dated 2026-12-01. Product P01 exists in the catalogue. Product X99 does not. The header occupies line 1.
- Line 2 — Order 001, line A, product P01, two units at INR 450.00. The key is new. Accept the line and add INR 900.00.
- Line 3 — The same order, line and values appear again. Count one duplicate and add INR 0.00.
- Line 4 — Order 002, line A, product X99, one unit at INR 200.00. Reject the unknown code and include line 4 in the exception file.

B101 ends with one accepted, one duplicate and one rejected row. The analyst confirms the correct code is P02 and submits just that corrected row as B102. The second batch adds INR 200.00. Combined gross sales are INR 1,100.00.

To explain the INR 900.00, open the B101 summary, find its accepted Silver line and follow the source reference to B101, line 2. The original file still shows exactly what the analyst submitted.

## 8. Failure recovery and access

A transaction makes several writes succeed or fail together. If a write fails, roll back the sales and row outcomes, then mark the batch failed in a separate transaction. The original file remains available for investigation.

On startup, the single backend marks any interrupted processing batch failed before taking new work. If the commit succeeded but the browser lost its connection, retrieving the batch shows the saved result. Check history before retrying.

Bind both applications to localhost. Use a dedicated database account and keep credentials outside Git. Log batch IDs, durations and error categories. Keep source values out of logs and escape spreadsheet formulas in downloaded exception text.

Use synthetic data for the pilot. Shared access requires authentication, permissions, retention rules and a tested backup and restore process.

## 9. How to verify the design

Use the acceptance tests in the product requirements document as the release checklist. Run each test against a known catalogue and an isolated database.
- AT-01 and AT-02 — Import 10,000 rows. Verify 9,800 accepted, 150 rejected and 50 duplicates. Replay the file. Expect 9,850 duplicates and 150 rejections, with no increase in sales.
- AT-03 and AT-04 — Remove a required header and confirm the batch fails without writing sales. Separately, change an accepted price and verify that the new row is rejected while the original remains intact.
- AT-05 and AT-06 — Reproduce B101 and B102, then interrupt a fresh import before commit. Restart the backend and retry. Compare the final sales with a clean run.

Measure three 10,000-row runs from upload to completed status. Record the computer specifications, file size and elapsed time for each run. The proposed target is 30 seconds per run. No benchmark has been performed yet.

## 10. Build order and future extensions

First define the database keys and relationships. Then test the importer directly with the three-row example. Add FastAPI routes and verify the responses before connecting Streamlit. This sequence isolates data errors from interface errors.

For the next reporting phase, add inventory, suppliers and expenses with separate validation rules. Give Power BI read-only access to approved Gold views. Check dashboard totals against the underlying SQL.

For AI questions, use approved queries for figures and retrieve supporting documents for policy answers. A model such as Gemini can explain the results and cite the source. If supporting data is missing, the answer should say so.

Before connecting multiple stores, confirm whether order IDs repeat between stores. If they do, include store_id in the unique key. Before cloud deployment, replace local background processing with durable jobs and move raw files to managed storage.


