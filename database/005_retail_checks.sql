-- Read only. Run each statement separately in pgAdmin after committing.
SELECT filename,row_count,imported_at FROM retail_v2.sources ORDER BY filename;
SELECT extract(year FROM month_start) AS year, count(*) AS months,
 sum(orders) AS orders, sum(sales_lines) AS sales_lines, sum(gross_inr) AS gross_inr
FROM retail_v2.monthly_sales GROUP BY 1 ORDER BY 1;
SELECT count(*) FILTER (WHERE received_on>due_on) AS late_orders,
 (SELECT count(*) FROM retail_v2.inventory WHERE on_hand=0) AS zero_stock_pairs
FROM retail_v2.purchase_orders;
SELECT s.store_name, count(DISTINCT o.order_id) AS orders,
 sum(l.quantity*l.unit_price_inr) AS gross_inr
FROM retail_v2.sales_orders o JOIN retail_v2.sales_lines l USING(order_id)
JOIN retail_v2.stores s USING(store_id) GROUP BY s.store_id,s.store_name ORDER BY gross_inr DESC;
