-- IntelliOps v1.0 | Run once in inteliops_database. Existing definitions cause rollback.
BEGIN;
DO $$ BEGIN
 IF current_database() <> 'inteliops_database' THEN RAISE EXCEPTION 'Select inteliops_database'; END IF;
END $$;
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;

CREATE DOMAIN silver.inr AS numeric CHECK (VALUE >= 0 AND VALUE < 1000000000000 AND VALUE = round(VALUE,2));
CREATE DOMAIN silver.code AS text CHECK (VALUE <> '' AND VALUE = btrim(VALUE));

CREATE TABLE silver.categories (
 category_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 category_name silver.code NOT NULL UNIQUE
);
CREATE TABLE silver.products (
 product_id silver.code PRIMARY KEY,
 product_name silver.code NOT NULL,
 category_id bigint NOT NULL REFERENCES silver.categories
);
CREATE TABLE silver.catalogues (
 version_id silver.code PRIMARY KEY,
 published_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE silver.catalogue_products (
 version_id silver.code REFERENCES silver.catalogues,
 product_id silver.code REFERENCES silver.products,
 PRIMARY KEY(version_id,product_id)
);
CREATE TABLE bronze.batches (
 batch_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 filename silver.code NOT NULL,
 source_bytes bytea NOT NULL,
 checksum_sha256 text GENERATED ALWAYS AS (encode(sha256(source_bytes),'hex')) STORED,
 received_at timestamptz NOT NULL DEFAULT now(),
 rule_version silver.code NOT NULL,
 version_id silver.code NOT NULL REFERENCES silver.catalogues,
 status text NOT NULL DEFAULT 'processing' CHECK(status IN ('processing','completed','failed')),
 failure_reason silver.code,
 CHECK ((status='failed') = (failure_reason IS NOT NULL)),
 UNIQUE(batch_id,version_id)
);
CREATE UNIQUE INDEX one_active_import ON bronze.batches(status) WHERE status='processing';
CREATE TABLE bronze.row_results (
 batch_id bigint REFERENCES bronze.batches,
 source_line integer CHECK(source_line>=2),
 outcome text NOT NULL CHECK(outcome IN ('accepted','duplicate','rejected')),
 errors jsonb NOT NULL DEFAULT '[]',
 CHECK(jsonb_typeof(errors)='array' AND (outcome='rejected')=(jsonb_array_length(errors)>0)),
 PRIMARY KEY(batch_id,source_line),
 UNIQUE(batch_id,source_line,outcome)
);
CREATE TABLE silver.customers (
 customer_id silver.code PRIMARY KEY,
 display_name silver.code NOT NULL
);
CREATE TABLE silver.stores (
 store_id silver.code PRIMARY KEY,
 store_name silver.code NOT NULL
);
CREATE TABLE silver.sales_orders (
 order_id silver.code PRIMARY KEY,
 sale_date date NOT NULL CHECK(isfinite(sale_date)),
 customer_id silver.code REFERENCES silver.customers,
 store_id silver.code REFERENCES silver.stores
);
CREATE TABLE silver.sales_lines (
 order_id silver.code REFERENCES silver.sales_orders,
 line_id silver.code,
 product_id silver.code NOT NULL,
 quantity integer NOT NULL CHECK(quantity>0),
 unit_price_inr silver.inr NOT NULL,
 batch_id bigint NOT NULL,
 source_line integer NOT NULL,
 outcome text GENERATED ALWAYS AS ('accepted'::text) STORED,
 version_id silver.code NOT NULL,
 PRIMARY KEY(order_id,line_id),
 UNIQUE(batch_id,source_line),
 FOREIGN KEY(batch_id,source_line,outcome) REFERENCES bronze.row_results(batch_id,source_line,outcome),
 FOREIGN KEY(batch_id,version_id) REFERENCES bronze.batches(batch_id,version_id),
 FOREIGN KEY(version_id,product_id) REFERENCES silver.catalogue_products
);
CREATE INDEX sales_by_product ON silver.sales_lines(product_id);
CREATE INDEX orders_by_date ON silver.sales_orders(sale_date);

CREATE TABLE silver.inventory (
 store_id silver.code REFERENCES silver.stores,
 product_id silver.code REFERENCES silver.products,
 on_hand integer NOT NULL CHECK(on_hand>=0),
 as_of timestamptz NOT NULL,
 PRIMARY KEY(store_id,product_id)
);
CREATE TABLE silver.suppliers (
 supplier_id silver.code PRIMARY KEY,
 supplier_name silver.code NOT NULL
);
CREATE TABLE silver.purchase_orders (
 po_id silver.code PRIMARY KEY,
 supplier_id silver.code NOT NULL REFERENCES silver.suppliers,
 store_id silver.code NOT NULL REFERENCES silver.stores,
 ordered_on date NOT NULL,
 due_on date NOT NULL CHECK(due_on>=ordered_on),
 received_on date CHECK(received_on>=ordered_on)
);
CREATE TABLE silver.purchase_order_items (
 po_id silver.code REFERENCES silver.purchase_orders,
 line_id silver.code,
 product_id silver.code NOT NULL REFERENCES silver.products,
 quantity integer NOT NULL CHECK(quantity>0),
 unit_cost_inr silver.inr NOT NULL,
 PRIMARY KEY(po_id,line_id)
);
CREATE TABLE silver.expenses (
 expense_id silver.code PRIMARY KEY,
 store_id silver.code NOT NULL REFERENCES silver.stores,
 incurred_on date NOT NULL,
 expense_type silver.code NOT NULL,
 amount_inr silver.inr NOT NULL
);
CREATE VIEW gold.batch_sales AS
SELECT b.batch_id,
 count(r.source_line) AS total_rows,
 count(*) FILTER(WHERE r.outcome='accepted') AS accepted,
 count(*) FILTER(WHERE r.outcome='duplicate') AS duplicates,
 count(*) FILTER(WHERE r.outcome='rejected') AS rejected,
 coalesce(sum(l.quantity*l.unit_price_inr),0.00) AS gross_sales_inr
FROM bronze.batches b LEFT JOIN bronze.row_results r USING(batch_id)
LEFT JOIN silver.sales_lines l USING(batch_id,source_line)
WHERE b.status='completed' GROUP BY b.batch_id;

CREATE VIEW gold.monthly_revenue AS
SELECT date_trunc('month',o.sale_date::timestamp)::date AS month_start,
 sum(l.quantity*l.unit_price_inr) AS gross_sales_inr
FROM silver.sales_lines l JOIN silver.sales_orders o USING(order_id)
JOIN bronze.batches b USING(batch_id)
WHERE b.status='completed' GROUP BY 1;
COMMIT;
SELECT table_schema,table_name,table_type FROM information_schema.tables
WHERE table_schema IN ('bronze','silver','gold') ORDER BY 1,2;
