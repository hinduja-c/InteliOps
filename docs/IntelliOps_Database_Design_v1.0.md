# IntelliOps Database Design
Version 1.0   /   PostgreSQL 19   /   22 December 2026

## 1. How a sale connects to its source

```mermaid
erDiagram
    catalogues ||--o{ catalogue_products : "includes"
    products ||--o{ catalogue_products : "belongs to"
    catalogues ||--o{ batches : "validates"
    batches ||--o{ row_results : "records"
    batches ||--o{ sales_lines : "imports"
    catalogue_products ||--o{ sales_lines : "permits"
    sales_orders ||--o{ sales_lines : "contains"
    stores |o--o{ sales_orders : "hosts"
    row_results ||--o| sales_lines : "source"
    customers |o--o{ sales_orders : "places"
```


A primary key identifies a record. A foreign key requires a matching record in another table. Read each arrow from the parent to its children. For example, one order can contain several lines, each identified by its order ID and line ID together.
The sales_lines table represents sales order items. Each line must match an accepted source row and a product listed in the batch’s catalogue version. The database also checks the outcome and version when linking those keys.
The CSV does not include a customer or store. Both links can stay empty. Order IDs must be unique across stores. If a second store reuses these IDs, revise the key before importing its records.


## 2. Stock, purchasing and expenses

```mermaid
erDiagram
    categories ||--o{ products : "classifies"
    products ||--o{ purchase_order_items : "ordered"
    products ||--o{ inventory : "stocked"
    stores ||--o{ inventory : "holds"
    purchase_orders ||--o{ purchase_order_items : "contains"
    suppliers ||--o{ purchase_orders : "fulfils"
    stores ||--o{ expenses : "incurs"
    stores ||--o{ purchase_orders : "receives"
```

Products and stores also appear in the sales diagram. Each repeated box represents the same table in both diagrams. All tables here belong to Silver.
- Inventory — A product can appear in many stores, and each store can stock many products. The pair identifies one current balance. The as_of field records when it was measured. Historical stock requires a separate snapshot table.
- Purchasing — One supplier fulfils a purchase order for one store. Each item records its quantity and unit cost. Compare received_on with due_on for whole-order delays. Partial receipts need a future receipts table.
- Expenses — Record each expense once for the store that incurred it. Aggregate expenses and sales separately by store and month before joining them. Joining individual expenses to individual sales would multiply both amounts.
- Categories — Each product belongs to one category. Changing a category name updates one record. Catalogue versions track membership only. Historical names and category changes would need separate versioning.


## 3. How the sales pilot works
- Bronze — batches keeps the original file, checksum, rule version, catalogue version and status. row_results stores one decision per data row. A rejection needs a nonempty JSON array of errors. Record the field and reason for each error.
- Silver — sales_orders holds the date once per order. sales_lines holds the product, quantity, price and source reference for each accepted line. Codes use text so 001 and 1 remain distinct.
- Gold — batch_sales returns counts and gross sales for every completed batch, including batches with zero accepted lines. monthly_revenue groups sales by sale month. Both views use quantity times the recorded unit price, before discounts and tax.

## 4. Rules for the importer
The database enforces unique order and line pairs, positive quantities, valid references and nonnegative amounts with at most two decimal places. The importer must validate the CSV format, trim identifiers and reject an inconsistent order date.
For an existing key, compare the order date, product, quantity and price. Mark an exact repeat as a duplicate. Reject changed values as a conflict and preserve the existing sale.
Save the batch first. In a second transaction, write decisions and sales, check that every accepted row has one sale and reconcile counts with the source. Only then mark the batch completed. On failure, roll back that transaction and record the failure separately.

## 5. Example and reporting limits
Order 001, line A, sells two units at INR 450. A repeat and an unknown product contribute nothing. Batch B101 reports INR 900. Correcting the unknown code in B102 adds INR 200. Monthly gross sales are INR 1,100.
The pilot records gross sales only. A purchase cost alone cannot establish profit on a particular sale. Returns, discounts, tax and inventory costing need agreed rules before publishing profitability.


## 6. Create the tables in pgAdmin 4
These scripts target inteliops_database on PostgreSQL 19. They assume the three schemas contain no conflicting IntelliOps objects. Keep any existing project data backed up before changing the schema.
- Step 1 — In Object Explorer, right-click inteliops_database and open Query Tool. Check the database name in the tab. Open 001_schema.sql from the project’s database folder.
- Step 2 — Review the script. It creates two domains for reusable code and money checks, 15 tables and two views. Run the whole file once with F5. Refresh Schemas in Object Explorer.
- Step 3 — Verify the result list. On an empty setup, expect two Bronze tables, thirteen Silver tables and two Gold views. Expand Tables under Bronze and Silver and Views under Gold.
- Step 4 — In a fresh Query Tool tab, open 002_check.sql and press F5. In Messages, look for PASS and ROLLBACK. The test removes its sample rows automatically. Identity numbers may advance.

## 7. What the test proves
The test supplies already classified rows. It checks that an unfinished batch stays out of the summary, a duplicate row cannot create a sale, a conflicting key is blocked and the two completed batches total INR 1,100.
The test does not parse CSV files or measure import speed. Those checks belong to the Python importer. The sample codes P01, P02 and order IDs 001 and 002 are intended for a fresh database.

## 8. If a script stops
If the Query Tool reports an aborted transaction, execute ROLLBACK in that tab. Read the first error in Messages. An existing object can mean the setup has already run. Inspect the object before making changes. The setup script never drops or replaces existing tables.
Before using the application, create a dedicated login with limited permissions. Keep published catalogue versions and completed batches read-only for routine use. The scripts leave account setup and access policies to the deployment step.
