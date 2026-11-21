"""Create business-ready extracts and a self-contained HTML analytics report."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

from .config import Settings
from .files import write_text_atomically

KPI_EXTRACTS = (
    "monthly_sales",
    "branch_performance",
    "product_performance",
    "category_performance",
)

# Restrict the Power BI export to fields used by the semantic model.
REPORT_FIELDS = {
    "FACTSALES": (
        "SALE_ID", "DATE_KEY", "PRODUCT_KEY", "CUSTOMER_KEY", "BRANCH_KEY", "QUANTITY",
        "NET_REVENUE", "DISCOUNT_AMOUNT", "NET_REVENUE_KHR", "DISCOUNT_AMOUNT_KHR",
    ),
    "DIMDATE": ("DATE_KEY", "FULL_DATE"),
    "DIMPRODUCT": ("PRODUCT_KEY", "PRODUCT_NAME", "CATEGORY"),
    "DIMBRANCH": ("BRANCH_KEY", "BRANCH_NAME", "REGION"),
    "DIMCUSTOMER": ("CUSTOMER_KEY", "CUSTOMER_ID", "SEGMENT"),
}


def render_sales_report(connection: sqlite3.Connection) -> str:
    """Embed only aggregated, non-identifying sales data in the offline report."""
    connection.row_factory = sqlite3.Row
    rows = connection.execute("""
        SELECT substr(d.full_date, 1, 7) AS month, b.branch_name AS branch,
               p.category, p.product_name AS product, c.segment,
               SUM(CAST(ROUND(f.net_revenue_khr * 100) AS INTEGER)) AS cents,
               SUM(f.quantity) AS units, COUNT(*) AS orders
        FROM FactSales f
        JOIN DimDate d USING (date_key)
        JOIN DimBranch b USING (branch_key)
        JOIN DimProduct p USING (product_key)
        JOIN DimCustomer c USING (customer_key)
        GROUP BY month, branch, p.category, product, c.segment
        ORDER BY month, branch, p.category, product, c.segment
    """)
    payload = json.dumps([dict(row) for row in rows], separators=(",", ":")).replace("<", "\\u003c")
    assets = Path(__file__).with_name("report")
    template = (assets / "index.html").read_text(encoding="utf-8")
    return (
        template.replace("/* REPORT_STYLE */", (assets / "style.css").read_text(encoding="utf-8"))
        .replace("/* REPORT_SCRIPT */", (assets / "report.js").read_text(encoding="utf-8"))
        .replace("REPORT_DATA", payload)
    )


def build_analytics_outputs(settings: Settings, warehouse_path: Path | None = None) -> Path:
    """Export KPI CSVs, a summary JSON file, and an offline HTML dashboard."""
    database = warehouse_path or settings.warehouse_path
    output_dir = settings.dashboard_path.parent
    output_dir.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(database)) as connection:
        connection.execute("BEGIN")
        html = render_sales_report(connection)
        model_data = {}
        for table, columns in REPORT_FIELDS.items():
            query = f"SELECT {', '.join(columns)} FROM {table} ORDER BY {columns[0]}"
            model_data[table] = {
                "columns": columns,
                "rows": [tuple(row) for row in connection.execute(query)],
            }
        frames = {}
        for name in KPI_EXTRACTS:
            query = (settings.project_root / "sql" / "kpis" / f"{name}.sql").read_text("utf-8")
            frames[name] = pd.read_sql_query(query, connection)
        totals = pd.read_sql_query(
            """
            SELECT ROUND(SUM(net_revenue_khr), 2) AS total_revenue_khr,
                   COUNT(DISTINCT sale_id) AS total_orders,
                   SUM(quantity) AS units_sold,
                   ROUND(AVG(net_revenue_khr), 2) AS average_order_value_khr
            FROM FactSales
            """,
            connection,
        ).iloc[0].to_dict()

    for name, frame in frames.items():
        frame.to_csv(output_dir / f"{name}.csv", index=False)
    write_text_atomically(output_dir / "power_bi.json", json.dumps(model_data, allow_nan=False))
    (output_dir / "kpi_summary.json").write_text(json.dumps(totals, indent=2), encoding="utf-8")

    settings.dashboard_path.write_text(html, encoding="utf-8")
    return settings.dashboard_path
