-- In pgAdmin run the whole file on inteliops_database after the retail_v2 import.
-- Only views are created or updated. All values cover synthetic retail_v2 data.
BEGIN;
DO $$ BEGIN
 IF current_database() <> 'inteliops_database' THEN RAISE EXCEPTION 'Select inteliops_database'; END IF;
END $$;
CREATE SCHEMA IF NOT EXISTS retail_reports;

-- One row per calendar month. Missing comparison periods return NULL.
CREATE OR REPLACE VIEW retail_reports.sales_trends AS
WITH months AS (
 SELECT m.*, lag(month_start) OVER w AS prior_month, lag(gross_inr) OVER w AS prior_inr
 FROM retail_v2.monthly_sales m WINDOW w AS (ORDER BY month_start)
)
SELECT m.month_start, m.orders, m.sales_lines, m.units, m.gross_inr,
 round(m.gross_inr/nullif(m.orders,0),2) AS avg_order_inr,
 CASE WHEN m.prior_month + interval '1 month'=m.month_start
      THEN round(100*(m.gross_inr-m.prior_inr)/nullif(m.prior_inr,0),2) END AS mom_pct,
 round(100*(m.gross_inr-y.gross_inr)/nullif(y.gross_inr,0),2) AS yoy_pct,
 sum(m.gross_inr) OVER (PARTITION BY extract(year FROM m.month_start) ORDER BY m.month_start) AS ytd_inr
FROM months m LEFT JOIN retail_v2.monthly_sales y
 ON y.month_start=m.month_start-interval '1 year';

-- Aggregate separately to avoid multiplying sales by expense rows.
CREATE OR REPLACE VIEW retail_reports.store_month AS
WITH sales AS (
 SELECT store_id,date_trunc('month',sale_date::timestamp)::date AS month_start,
 count(DISTINCT order_id) AS orders,sum(quantity*unit_price_inr) AS gross_inr
 FROM retail_v2.sales_orders JOIN retail_v2.sales_lines USING(order_id) GROUP BY 1,2
), costs AS (
 SELECT store_id,date_trunc('month',incurred_on::timestamp)::date AS month_start,
 sum(amount_inr) AS expenses_inr FROM retail_v2.expenses GROUP BY 1,2
)
SELECT store_id,store_name,month_start,coalesce(orders,0) AS orders,
 coalesce(gross_inr,0) AS gross_inr,coalesce(expenses_inr,0) AS expenses_inr
FROM sales FULL JOIN costs USING(store_id,month_start) JOIN retail_v2.stores USING(store_id);

-- One row per product for the full snapshot, including products with no sales.
CREATE OR REPLACE VIEW retail_reports.product_performance AS
WITH totals AS (
 SELECT product_id,coalesce(sum(quantity),0) AS units,
 coalesce(sum(quantity*unit_price_inr),0) AS gross_inr
 FROM retail_v2.products LEFT JOIN retail_v2.sales_lines USING(product_id) GROUP BY product_id
)
SELECT product_id,product_name,category_name,units,gross_inr,
 dense_rank() OVER (ORDER BY gross_inr DESC) AS revenue_rank,
 round(100*gross_inr/nullif(sum(gross_inr) OVER (),0),2) AS share_pct
FROM totals JOIN retail_v2.products USING(product_id) JOIN retail_v2.categories USING(category_id);

-- Collapse lines into orders before calculating customer averages.
CREATE OR REPLACE VIEW retail_reports.customer_activity AS
WITH orders AS (
 SELECT customer_id,order_id,sale_date,sum(quantity*unit_price_inr) AS amount
 FROM retail_v2.sales_orders JOIN retail_v2.sales_lines USING(order_id) GROUP BY 1,2,3
)
SELECT customer_id, count(order_id) AS order_count, max(sale_date) AS last_purchase,
 coalesce(sum(amount),0) AS gross_inr, round(avg(amount),2) AS avg_order_inr
FROM retail_v2.customers LEFT JOIN orders USING(customer_id) GROUP BY customer_id;

-- Count each purchase order once, regardless of its number of items.
CREATE OR REPLACE VIEW retail_reports.supplier_delivery AS
SELECT supplier_id,supplier_name,count(po_id) AS purchase_orders,
 count(*) FILTER (WHERE received_on>due_on) AS late_orders,
 round(100.0*count(*) FILTER (WHERE received_on>due_on)/nullif(count(po_id),0),2) AS late_pct,
 round(avg(received_on-due_on) FILTER (WHERE received_on>due_on),2) AS avg_days_when_late
FROM retail_v2.suppliers LEFT JOIN retail_v2.purchase_orders USING(supplier_id) GROUP BY 1,2;

-- A point-in-time snapshot, not historical stock movements.
CREATE OR REPLACE VIEW retail_reports.stock_snapshot AS
SELECT store_id,store_name,product_id,product_name,category_name,on_hand,as_of,
 on_hand=0 AS out_of_stock
FROM retail_v2.inventory JOIN retail_v2.stores USING(store_id)
JOIN retail_v2.products USING(product_id) JOIN retail_v2.categories USING(category_id);
COMMIT;

-- Expected for the original snapshot: 36 months, 50000 orders, 292492696 INR.
SELECT count(*) AS months, sum(orders) AS orders, sum(gross_inr) AS gross_inr
FROM retail_reports.sales_trends;
