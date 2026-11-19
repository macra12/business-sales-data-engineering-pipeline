SELECT d.year || '-' || printf('%02d', d.month) AS sales_month,
       ROUND(SUM(f.net_revenue_khr), 2) AS net_revenue_khr,
       COUNT(DISTINCT f.sale_id) AS orders
FROM FactSales f JOIN DimDate d ON d.date_key = f.date_key
GROUP BY d.year, d.month ORDER BY d.year, d.month;
