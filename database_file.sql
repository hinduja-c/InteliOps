SELECT
    'Categories' AS table_name,
    COUNT(*) AS total_records
FROM silver.categories

UNION ALL

SELECT 'Products', COUNT(*)
FROM silver.products

UNION ALL

SELECT 'Customers', COUNT(*)
FROM silver.customers

UNION ALL

SELECT 'Stores', COUNT(*)
FROM silver.stores

UNION ALL

SELECT 'Suppliers', COUNT(*)
FROM silver.suppliers

UNION ALL

SELECT 'Sales Orders', COUNT(*)
FROM silver.sales_orders

UNION ALL

SELECT 'Sales Lines', COUNT(*)
FROM silver.sales_lines

UNION ALL

SELECT 'Inventory', COUNT(*)
FROM silver.inventory

UNION ALL

SELECT 'Purchase Orders', COUNT(*)
FROM silver.purchase_orders

UNION ALL

SELECT 'Expenses', COUNT(*)
FROM silver.expenses;