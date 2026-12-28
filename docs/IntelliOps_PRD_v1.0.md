# IntelliOps Product Requirements Document
Version 1.0   /   Draft for review   /   21 December 2026

## 1. Executive summary
IntelliOps will help retail teams answer business questions from sales, inventory, purchasing and expense records. The first release lets an analyst import sales lines, identify errors and verify the value of accepted sales before anyone uses the figures in a report.

## 2. Business problem
A store sends a sales export twice. A second store submits product codes with missing leading zeros. Combining the files can inflate revenue or assign sales to the wrong product. A manager who sees only the final total cannot tell which rows caused the discrepancy.

## 3. Objectives
Give every submitted row a traceable outcome. Let analysts correct errors without counting a sale twice. Make it possible to reproduce a reported total from the original files and the rules applied to them.

## 4. Users and decisions
- Retail analyst — Upload a file, review rejected lines and resubmit corrections. Decide whether the batch is ready for reporting.
- Operations lead — Review import history and unresolved conflicts. Decide which source records need investigation.
- Manager — In a later release, compare product sales and stock levels to decide what to reorder.

## 5. First release scope
The proposed pilot supports one analyst working locally with synthetic retail data, a product catalogue and sales CSV files in Indian rupees. It includes a batch summary, downloadable exceptions and a gross sales total for each batch.
Excel imports, returns, multiple currencies, live integrations, inventory recommendations and AI answers follow in later phases. The pilot will not place orders or modify source systems.


## 6. Functional requirements
- FR-01   Upload. Accept a UTF-8 CSV with a header. Check required columns before processing. Explain missing headers or unreadable files and write no sales from them.
- FR-02   Record the source. Assign a batch ID and record the file name, checksum, receipt time, original contents and validation rule version. Preserve original row numbers.
- FR-03   Validate. Apply the rules below. Give each data row exactly one outcome, either accepted, rejected or duplicate. A rejection may have several reasons.
- FR-04   Prevent double counting. Compare valid rows by order ID and line ID. Skip identical repeats. Reject changed values for an existing key as a conflict. Keep the first valid record.
- FR-05   Report results. Show all three counts and the accepted gross sales value. Provide a CSV of rejected rows with source row, field and reason. Allow lookup by batch ID.

## 7. Sales data requirements
One row represents one product line on an order. The pilot assumes order IDs are unique across stores. Confirm this with the data owner before using real exports.
- order_id and line_id — Required text. Trim surrounding spaces and preserve leading zeros. The pair identifies a sale line.
- sale_date — A real calendar date in YYYY-MM-DD format.
- product_id — Required text matching a code in the pilot catalogue. Reject unknown codes without guessing a match.
- quantity — A positive whole number. Reject negative values and fractions.
- unit_price_inr — A nonnegative decimal with up to two decimal places, excluding tax and before discounts.

Gross sales equals the sum of quantity multiplied by unit price across accepted lines only. Use decimal arithmetic and display two decimal places. A batch with no accepted lines contributes INR 0.00.


## 8. Analyst workflow
An analyst selects a sales file in Streamlit and submits it. The application returns a batch ID and shows the import status. After processing, the analyst checks the row counts, downloads exceptions and corrects the source data.
For example, a file contains two units at INR 450.00, an identical repeat and a line with an unknown product. The summary shows one accepted line, one duplicate, one rejection and INR 900.00 in gross sales.
After verifying the product code, the analyst submits the corrected line for one unit at INR 200.00. The new batch adds INR 200.00. The combined total is INR 1,100.00. Both batches remain available for review.

## 9. Reliability and access
- Commit accepted lines and their outcomes together. If processing fails, mark the batch failed and keep partial results out of reports. A retry must be safe.
- Restrict the pilot to the local operator. Keep credentials outside the repository and exclude raw row values from application logs. Use synthetic data until access and retention rules are approved.
- Show whether a batch is processing, complete or failed. For failures, explain the next action and retain the batch ID for troubleshooting.

## 10. Technical approach
Streamlit provides the upload and results screens. FastAPI receives files and serves batch history. Python and pandas parse the data. PostgreSQL enforces unique sale keys and stores the reporting data.
The Bronze layer preserves source records. Silver contains validated, typed sales lines linked to their source. Gold calculates reporting totals from Silver. This separation lets analysts trace a discrepancy back to the uploaded row.

## 11. Proposed success measures
All completed batches must reconcile exactly. Replays must add zero sales. The pilot target is 10,000 rows in 30 seconds or less in each of three local runs. Record hardware and elapsed times before accepting the target.


## 12. Development roadmap
- Foundation — Prepare the Python environment, Git repository, PostgreSQL schema, product catalogue and repeatable test files.
- Sales pilot — Deliver upload, validation, batch history and exception download. Pass the acceptance tests below before expanding scope.
- Retail reporting — Add Excel, stock, suppliers, purchase orders and expenses. Reconcile Power BI dashboards with SQL totals before adding alerts and scheduled reports.
- AI and deployment — Test Gemini answers against verified metrics. Use retrieval from approved documents for policy questions and show sources. Evaluate Docker and Google Cloud deployment after access controls are tested.

## 13. Risks and open decisions
- Store identifiers. If stores reuse order numbers, include store_id in the sales key before importing multiple stores.
- Corrections. The pilot flags changes to accepted lines for review. Agree who may reverse a sale and how to record the audit trail before enabling edits.
- Source quality. Assign a catalogue owner and define how often codes are refreshed. Confirm currency, tax and discount conventions against a sample export.

## 14. Acceptance tests for the sales pilot
- AT-01   Import 10,000 rows with 9,800 distinct valid lines, 150 invalid lines and 50 identical repeats. Expect 9,800 accepted, 150 rejected and 50 duplicates. The exception file must contain 150 data rows.
- AT-02   Replay that file. Expect zero accepted, 150 rejected and 9,850 duplicates. Confirm the cumulative sales total is unchanged.
- AT-03   Remove sale_date from the header. Expect a message naming the missing field and no new sales.
- AT-04   Change the price of an accepted line and resubmit it. Expect a conflict and the original price to remain in reports.
- AT-05   Reproduce the worked example in section 8. Verify both batch totals and trace each accepted line to its source row.
- AT-06   Interrupt a batch before commit. Verify no partial sales appear. Retry and compare the result with a clean run.
