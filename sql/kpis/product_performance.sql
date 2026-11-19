SELECT p.product_name, p.category,
       ROUND(SUM(f.net_revenue_khr), 2) AS net_revenue_khr,
       SUM(f.quantity) AS units_sold
FROM FactSales f JOIN DimProduct p ON p.product_key = f.product_key
GROUP BY p.product_name, p.category ORDER BY net_revenue_khr DESC;
