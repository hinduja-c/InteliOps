-- Run through import_retail.py, which manages the transaction.
CREATE SCHEMA retail_v2;
SET LOCAL search_path = pg_catalog, retail_v2;
CREATE DOMAIN retail_v2.code AS text NOT NULL CHECK (VALUE <> '' AND VALUE = btrim(VALUE));
CREATE DOMAIN retail_v2.money_inr AS numeric NOT NULL CHECK
 (VALUE >= 0 AND VALUE < 1000000000000 AND round(VALUE,2)=VALUE);
CREATE TABLE retail_v2.sources (
 filename text PRIMARY KEY, contents bytea NOT NULL, row_count integer NOT NULL,
 checksum text GENERATED ALWAYS AS (encode(sha256(contents),'hex')) STORED,
 imported_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE retail_v2.categories(category_id code PRIMARY KEY, category_name code UNIQUE);
CREATE TABLE retail_v2.stores(store_id code PRIMARY KEY, store_name code UNIQUE);
CREATE TABLE retail_v2.customers(customer_id code PRIMARY KEY, display_name code);
CREATE TABLE retail_v2.suppliers(supplier_id code PRIMARY KEY, supplier_name code);
CREATE TABLE retail_v2.products(
 product_id code PRIMARY KEY, category_id code REFERENCES categories,
 product_name code, price_inr money_inr
);
CREATE TABLE retail_v2.sales_orders(
 order_id code PRIMARY KEY, sale_date date NOT NULL CHECK(sale_date BETWEEN '2023-01-01' AND '2025-12-31'),
 customer_id code REFERENCES customers, store_id code REFERENCES stores
);
CREATE TABLE retail_v2.sales_lines(
 order_id code REFERENCES sales_orders, line_id integer CHECK(line_id>0),
 product_id code REFERENCES products, quantity integer NOT NULL CHECK(quantity>0),
 unit_price_inr money_inr, PRIMARY KEY(order_id,line_id), UNIQUE(order_id,product_id)
);
CREATE TABLE retail_v2.inventory(
 store_id code REFERENCES stores, product_id code REFERENCES products,
 on_hand integer NOT NULL CHECK(on_hand>=0), as_of timestamptz NOT NULL,
 PRIMARY KEY(store_id,product_id)
);
CREATE TABLE retail_v2.purchase_orders(
 po_id code PRIMARY KEY, supplier_id code REFERENCES suppliers, store_id code REFERENCES stores,
 ordered_on date NOT NULL, due_on date NOT NULL CHECK(due_on>=ordered_on),
 received_on date NOT NULL CHECK(received_on>=ordered_on)
);
CREATE TABLE retail_v2.purchase_order_items(
 po_id code REFERENCES purchase_orders, line_id integer CHECK(line_id>0),
 product_id code REFERENCES products, quantity integer NOT NULL CHECK(quantity>0),
 unit_cost_inr money_inr, PRIMARY KEY(po_id,line_id)
);
CREATE TABLE retail_v2.expenses(
 expense_id code PRIMARY KEY, store_id code REFERENCES stores, incurred_on date NOT NULL,
 expense_type code, amount_inr money_inr
);
CREATE VIEW retail_v2.monthly_sales AS
SELECT date_trunc('month',sale_date::timestamp)::date AS month_start,
 count(DISTINCT order_id) AS orders, count(*) AS sales_lines,
 sum(quantity) AS units, sum(quantity*unit_price_inr) AS gross_inr
FROM sales_orders JOIN sales_lines USING(order_id) GROUP BY 1;
