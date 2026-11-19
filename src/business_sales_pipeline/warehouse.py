"""Build and load the SQLite analytical warehouse."""

from __future__ import annotations

import json
import logging
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from .config import Settings
from .currency import KHR_AMOUNTS, with_riel

LOGGER = logging.getLogger(__name__)


def _date_dimension(sales: pd.DataFrame) -> pd.DataFrame:
    dates = pd.to_datetime(sales["sale_date"]).drop_duplicates().sort_values()
    return pd.DataFrame(
        {
            "date_key": dates.dt.strftime("%Y%m%d").astype("int64"),
            "full_date": dates.dt.strftime("%Y-%m-%d"),
            "day": dates.dt.day,
            "month": dates.dt.month,
            "month_name": dates.dt.month_name(),
            "quarter": dates.dt.quarter,
            "year": dates.dt.year,
            "day_of_week": dates.dt.day_name(),
        }
    )


def _with_surrogate_key(frame: pd.DataFrame, key_name: str) -> pd.DataFrame:
    result = frame.reset_index(drop=True).copy()
    result.insert(0, key_name, range(1, len(result) + 1))
    return result


def load_warehouse(settings: Settings, processed_dir: Path) -> Path:
    """Create the star schema and atomically replace the current analytical snapshot."""
    settings.ensure_directories()
    products = pd.read_csv(processed_dir / "products.csv")
    customers = pd.read_csv(processed_dir / "customers.csv")
    branches = pd.read_csv(processed_dir / "branches.csv")
    sales = pd.read_csv(processed_dir / "sales.csv")
    if not set(KHR_AMOUNTS).issubset(sales.columns):
        sales = with_riel(sales, settings.project_root / "config" / "monthly_fx.csv")
        sales[list(KHR_AMOUNTS)] = sales[list(KHR_AMOUNTS)].astype(float)
    quality = json.loads((processed_dir / "quality_report.json").read_text(encoding="utf-8"))

    dim_date = _date_dimension(sales)
    dim_product = _with_surrogate_key(products, "product_key")
    dim_customer = _with_surrogate_key(customers, "customer_key")
    dim_branch = _with_surrogate_key(branches, "branch_key")

    fact = sales.merge(
        dim_date[["date_key", "full_date"]],
        left_on="sale_date",
        right_on="full_date",
    )
    fact = fact.merge(dim_product[["product_key", "product_id"]], on="product_id")
    fact = fact.merge(dim_customer[["customer_key", "customer_id"]], on="customer_id")
    fact = fact.merge(dim_branch[["branch_key", "branch_id"]], on="branch_id")
    if len(fact) != len(sales) or not fact["sale_id"].is_unique:
        raise ValueError("Expected one warehouse fact for each accepted sale")
    fact = fact[
        [
            "sale_id",
            "date_key",
            "product_key",
            "customer_key",
            "branch_key",
            "quantity",
            "unit_price",
            "discount_rate",
            "gross_revenue",
            "discount_amount",
            "net_revenue",
            "payment_method",
            *KHR_AMOUNTS,
        ]
    ].reset_index(drop=True)
    fact.insert(0, "sale_key", range(1, len(fact) + 1))

    schema_sql = (settings.project_root / "sql" / "schema.sql").read_text(encoding="utf-8")
    with closing(sqlite3.connect(settings.warehouse_path)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(schema_sql)
        connection.execute("BEGIN IMMEDIATE")
        columns = {row[1] for row in connection.execute("PRAGMA table_info(FactSales)")}
        for name in KHR_AMOUNTS:
            if name not in columns:
                connection.execute(f"ALTER TABLE FactSales ADD COLUMN {name} REAL")
        for table in ("FactSales", "DimDate", "DimProduct", "DimCustomer", "DimBranch"):
            connection.execute(f"DELETE FROM {table}")

        for table, frame in (
            ("DimDate", dim_date), ("DimProduct", dim_product), ("DimCustomer", dim_customer),
            ("DimBranch", dim_branch), ("FactSales", fact),
        ):
            fields = ", ".join(f'"{field}"' for field in frame.columns)
            placeholders = ", ".join("?" for _ in frame.columns)
            connection.executemany(
                f"INSERT INTO {table} ({fields}) VALUES ({placeholders})",
                frame.itertuples(index=False, name=None),
            )

        metrics = quality["metrics"]
        connection.execute(
            """
            INSERT OR REPLACE INTO PipelineRun (
                run_id, loaded_at_utc, status, input_sales_rows,
                accepted_sales_rows, rejected_sales_rows, rejected_sales_ratio
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                quality["run_id"],
                datetime.now(UTC).isoformat(),
                quality["status"],
                metrics["input_sales_rows"],
                metrics["accepted_sales_rows"],
                metrics["rejected_sales_rows"],
                metrics["rejected_sales_ratio"],
            ),
        )
        connection.execute("DELETE FROM DataQualityResult WHERE run_id = ?", (quality["run_id"],))
        connection.executemany(
            """
            INSERT INTO DataQualityResult (
                run_id, dataset, check_name, affected_rows, action, severity, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    quality["run_id"],
                    check["dataset"],
                    check["check"],
                    check["affected_rows"],
                    check["action"],
                    check["severity"],
                    check["status"],
                )
                for check in quality["checks"]
            ],
        )
        connection.commit()

    LOGGER.info("Loaded %s fact rows into %s", len(fact), settings.warehouse_path)
    return settings.warehouse_path
