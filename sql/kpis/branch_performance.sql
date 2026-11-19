SELECT b.branch_name, b.region,
       ROUND(SUM(f.net_revenue_khr), 2) AS net_revenue_khr,
       SUM(f.quantity) AS units_sold
FROM FactSales f JOIN DimBranch b ON b.branch_key = f.branch_key
GROUP BY b.branch_name, b.region ORDER BY net_revenue_khr DESC;
