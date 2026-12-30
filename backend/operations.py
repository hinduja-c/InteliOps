"""Read-only retail analytics. Bind the same reporting year as the sales routes."""
from typing import Annotated
from fastapi import Query

Period = Annotated[int | None, Query(ge=2023, le=2025)]


def register(app, read):
    @app.get("/api/v1/customers")
    def customers(year: Period = None):
        """RFM for registered customers. Recency is measured at period end."""
        return read("""
            WITH purchases AS (
                SELECT customer_id, count(distinct order_id) AS orders,
                       max(sale_date) AS last_purchase,
                       sum(quantity*unit_price_inr) AS gross_inr
                FROM retail_v2.sales_orders JOIN retail_v2.sales_lines USING(order_id)
                WHERE %(year)s::int IS NULL OR extract(year FROM sale_date)=%(year)s
                GROUP BY customer_id
            ), scores AS (
                SELECT *, make_date(coalesce(%(year)s::int,2025),12,31)-last_purchase AS days_since,
                       1+floor(5*percent_rank() OVER (ORDER BY last_purchase))::int AS r,
                       1+floor(5*percent_rank() OVER (ORDER BY orders))::int AS f,
                       1+floor(5*percent_rank() OVER (ORDER BY gross_inr))::int AS m
                FROM purchases
            )
            SELECT customer_id,display_name,last_purchase,days_since,
                   coalesce(orders,0) AS orders,coalesce(gross_inr,0) AS gross_inr,
                   CASE WHEN orders IS NOT NULL THEN
                       concat(least(5,r),least(5,f),least(5,m)) END AS rfm,
                   CASE WHEN orders IS NULL THEN 'No purchase'
                        WHEN days_since>180 THEN 'Inactive'
                        WHEN orders=1 THEN 'One order'
                        WHEN r>=4 AND f>=4 AND m>=4 THEN 'Champions'
                        ELSE 'Repeat' END AS segment
            FROM retail_v2.customers LEFT JOIN scores USING(customer_id)
            ORDER BY gross_inr DESC,customer_id
        """, year)

    @app.get("/api/v1/suppliers")
    def suppliers(year: Period = None):
        """Delivery performance by purchase order placement year."""
        return read("""
            WITH totals AS (
                SELECT supplier_id,count(*) AS orders,
                       count(*) FILTER (WHERE received_on>due_on) AS late,
                       round(avg(received_on-due_on) FILTER (WHERE received_on>due_on),1) AS delay_days
                FROM retail_v2.purchase_orders
                WHERE %(year)s::int IS NULL OR extract(year FROM ordered_on)=%(year)s
                GROUP BY supplier_id
            )
            SELECT supplier_id,supplier_name,coalesce(orders,0) AS orders,
                   coalesce(late,0) AS late,delay_days,
                   round(100.0*(orders-late)/nullif(orders,0),2) AS on_time_pct,
                   CASE WHEN orders>0 THEN dense_rank() OVER
                     (ORDER BY (orders-late)::numeric/nullif(orders,0) DESC NULLS LAST) END AS reliability_rank
            FROM retail_v2.suppliers LEFT JOIN totals USING(supplier_id)
            ORDER BY reliability_rank NULLS LAST,supplier_id
        """, year)

    @app.get("/api/v1/inventory")
    def inventory():
        """Latest supplied snapshot only. No historical balances are inferred."""
        return read("""
            SELECT store_name,product_id,product_name,category_name,on_hand,
                   (as_of AT TIME ZONE 'Asia/Kolkata')::date AS snapshot_date
            FROM retail_reports.stock_snapshot ORDER BY on_hand,store_id,product_id
        """, None)

    @app.get("/api/v1/expenses")
    def expenses(year: Period = None):
        """Flag unusually high expenses within each type in the selected period."""
        return read("""
            WITH base AS (
                SELECT expense_id,incurred_on,store_name,expense_type,amount_inr
                FROM retail_v2.expenses JOIN retail_v2.stores USING(store_id)
                WHERE %(year)s::int IS NULL OR extract(year FROM incurred_on)=%(year)s
            ), bounds AS (
                SELECT expense_type,percentile_cont(0.25) WITHIN GROUP (ORDER BY amount_inr) AS q1,
                       percentile_cont(0.75) WITHIN GROUP (ORDER BY amount_inr) AS q3
                FROM base GROUP BY expense_type
            )
            SELECT base.*, q3+1.5*(q3-q1) AS threshold_inr,
                   amount_inr>q3+1.5*(q3-q1) AS flagged
            FROM base JOIN bounds USING(expense_type)
            ORDER BY incurred_on,expense_id
        """, year)
