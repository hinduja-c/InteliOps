-- IntelliOps | 2025 synthetic pilot. Select one numbered query at a time and press F5.
-- 1. Compare each month to the original sales.csv after validation and deduplication.
WITH expected(month_start, expected_inr) AS (VALUES
    (DATE '2025-01-01', 3599338.96),
    (DATE '2025-02-01', 3068246.81),
    (DATE '2025-03-01', 3392020.98),
    (DATE '2025-04-01', 3558648.72),
    (DATE '2025-05-01', 3386905.94),
    (DATE '2025-06-01', 3140852.25),
    (DATE '2025-07-01', 3372281.31),
    (DATE '2025-08-01', 3335967.97),
    (DATE '2025-09-01', 3322631.81),
    (DATE '2025-10-01', 3153202.01),
    (DATE '2025-11-01', 3154339.06),
    (DATE '2025-12-01', 3260938.31)
), comparison AS (
    SELECT e.*, g.gross_sales_inr AS actual_inr
    FROM expected e LEFT JOIN gold.monthly_revenue g USING (month_start)
)
SELECT month_start, expected_inr, actual_inr, actual_inr - expected_inr AS difference_inr,
       CASE WHEN actual_inr IS NULL THEN 'MISSING'
            WHEN actual_inr = expected_inr THEN 'PASS' ELSE 'CHECK' END AS result,
       count(*) FILTER (WHERE actual_inr = expected_inr) OVER () AS months_matched,
       sum(actual_inr) OVER () AS annual_inr
FROM comparison ORDER BY month_start;

-- 2. Annual sales, unique orders and average order value (AOV).
WITH orders AS (
    SELECT o.order_id, sum(l.quantity*l.unit_price_inr) AS order_inr,
           sum(l.quantity) AS units, count(*) AS lines
    FROM silver.sales_orders o JOIN silver.sales_lines l USING(order_id)
    JOIN bronze.batches b USING(batch_id)
    WHERE b.status='completed' AND o.sale_date >= DATE '2025-01-01'
      AND o.sale_date < DATE '2026-01-01'
    GROUP BY o.order_id
)
SELECT count(*) AS orders, sum(lines) AS sales_lines, sum(units) AS units_sold,
       sum(order_inr) AS gross_inr, round(avg(order_inr),2) AS avg_order_inr
FROM orders;

-- 3. Calendar-month growth, year-to-date total and revenue rank.
WITH monthly AS (
    SELECT month_start, gross_sales_inr,
           lag(month_start) OVER w AS prev_month,
           lag(gross_sales_inr) OVER w AS prev_inr
    FROM gold.monthly_revenue
    WHERE month_start >= DATE '2025-01-01' AND month_start < DATE '2026-01-01'
    WINDOW w AS (ORDER BY month_start)
)
SELECT month_start, gross_sales_inr,
       CASE WHEN prev_month + interval '1 month' = month_start THEN
           round(100*(gross_sales_inr-prev_inr)/nullif(prev_inr,0),2)
       END AS growth_pct,
       sum(gross_sales_inr) OVER (ORDER BY month_start) AS ytd_inr,
       dense_rank() OVER (ORDER BY gross_sales_inr DESC) AS sales_rank
FROM monthly ORDER BY month_start;

-- 4. Product contribution. Percentages may not add up to 100 after rounding.
WITH products AS (
    SELECT p.product_id, p.product_name, sum(l.quantity) AS units_sold,
           sum(l.quantity*l.unit_price_inr) AS gross_inr
    FROM silver.sales_lines l JOIN silver.products p USING(product_id)
    JOIN silver.sales_orders o USING(order_id) JOIN bronze.batches b USING(batch_id)
    WHERE b.status='completed' AND o.sale_date >= DATE '2025-01-01'
      AND o.sale_date < DATE '2026-01-01'
    GROUP BY p.product_id,p.product_name
)
SELECT dense_rank() OVER (ORDER BY gross_inr DESC) AS sales_rank,
       product_id, product_name, units_sold, gross_inr,
       round(100*gross_inr/nullif(sum(gross_inr) OVER (),0),2) AS share_pct
FROM products ORDER BY sales_rank, product_id;
