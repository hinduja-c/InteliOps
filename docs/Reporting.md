# Shared reporting views

Open database/006_reporting_views.sql in pgAdmin on inteliops_database after the retail snapshot is saved. Run the entire file with F5. It creates or updates six views under retail_reports. The original snapshot returns 36 months, 50,000 orders and INR 292,492,696. It does not change retail_v2 data.

| View | One row represents | Example question |
| --- | --- | --- |
| sales_trends | Calendar month | How did sales change from the same month last year? |
| store_month | Store and month with activity | Which store earned the most gross sales? |
| product_performance | Product across all three years | What share of sales came from each product? |
| customer_activity | Customer across all three years | How many customers bought more than once? |
| supplier_delivery | Supplier across all three years | How often were deliveries late? |
| stock_snapshot | Store and product at year end | Which products had zero units on hand? |

Try this in Query Tool after installation.

```sql
SELECT month_start, gross_inr, mom_pct, yoy_pct
FROM retail_reports.sales_trends
ORDER BY month_start DESC LIMIT 12;
```

Growth is already expressed as a percentage. Missing comparisons are NULL. For a multi-month average order value divide summed sales by summed orders. Stock is a single snapshot. Expenses exclude inventory costing, so subtracting them from sales does not establish profit.

## Planned application

The first FastAPI endpoint, GET /sales/monthly, will read sales_trends. The Streamlit screen will request that endpoint and plot the results. A later upload screen will need a new import workflow because the current retail importer accepts only the fixed training snapshot. Power BI can query these views independently through a read-only database login.
