from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from business_sales_pipeline.config import load_settings
from business_sales_pipeline.currency import KHR_AMOUNTS, with_riel
from business_sales_pipeline.pipeline import run_pipeline
from business_sales_pipeline.snowflake_sync import snapshot_statements
from business_sales_pipeline.warehouse import load_warehouse


def _temporary_project(tmp_path: Path) -> Path:
    project_root = Path(__file__).resolve().parents[1]
    for relative in ("config", "sql", "data/source"):
        source = project_root / relative
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, target)
    return tmp_path


def test_end_to_end_pipeline_builds_valid_star_schema(tmp_path: Path) -> None:
    root = _temporary_project(tmp_path)
    settings = load_settings(root)
    result = run_pipeline(settings, run_id="pytest_run")

    assert result.warehouse_path.exists()
    assert result.dashboard_path.exists()
    quality = json.loads(
        (result.processed_directory / "quality_report.json").read_text(encoding="utf-8")
    )
    assert quality["status"] == "passed"
    assert quality["metrics"]["accepted_sales_rows"] == 24
    assert quality["metrics"]["rejected_sales_rows"] == 6

    with sqlite3.connect(result.warehouse_path) as connection:
        fact_rows = connection.execute("SELECT COUNT(*) FROM FactSales").fetchone()[0]
        orphan_rows = connection.execute(
            """
            SELECT COUNT(*) FROM FactSales f
            LEFT JOIN DimProduct p ON p.product_key = f.product_key
            LEFT JOIN DimCustomer c ON c.customer_key = f.customer_key
            LEFT JOIN DimBranch b ON b.branch_key = f.branch_key
            WHERE p.product_key IS NULL OR c.customer_key IS NULL OR b.branch_key IS NULL
            """
        ).fetchone()[0]
    assert fact_rows == 24
    assert orphan_rows == 0


def test_cleaned_sales_have_valid_business_values(tmp_path: Path) -> None:
    root = _temporary_project(tmp_path)
    result = run_pipeline(load_settings(root), run_id="quality_test")
    sales = pd.read_csv(result.processed_directory / "sales.csv")

    assert sales["sale_id"].is_unique
    assert sales["quantity"].gt(0).all()
    assert sales["unit_price"].gt(0).all()
    assert sales["discount_rate"].between(0, 1).all()
    assert sales["net_revenue"].ge(0).all()
    assert "CUST_UNKNOWN" in set(sales["customer_id"])


def test_riel_reconciles_across_sales_warehouse_and_export(tmp_path: Path) -> None:
    result = run_pipeline(load_settings(_temporary_project(tmp_path)), run_id="khr")
    sales = pd.read_csv(result.processed_directory / "sales.csv")
    gross = (sales.gross_revenue_khr * 100).round()
    discounts = (sales.discount_amount_khr * 100).round()
    net = (sales.net_revenue_khr * 100).round()
    assert (gross - discounts == net).all()
    assert sum(net) == 337454107
    with sqlite3.connect(result.warehouse_path) as db:
        assert db.execute(
            "SELECT ROUND(SUM(net_revenue),2), ROUND(SUM(net_revenue_khr),2), SUM(quantity) "
            "FROM FactSales"
        ).fetchone() == (26305.30, 3374541.07, 108)
        block, verify = snapshot_statements(db)
    assert "actual <> 337454107" in block
    assert "SUM(NET_REVENUE_KHR)" in verify
    summary = json.loads((result.dashboard_path.parent / "kpi_summary.json").read_text())
    assert summary["total_revenue_khr"] == 3374541.07
    snapshot = json.loads((result.dashboard_path.parent / "power_bi.json").read_text())
    assert set(snapshot) == {"FACTSALES", "DIMDATE", "DIMPRODUCT", "DIMBRANCH", "DIMCUSTOMER"}
    assert snapshot["DIMCUSTOMER"]["columns"] == ["CUSTOMER_KEY", "CUSTOMER_ID", "SEGMENT"]
    fact = pd.DataFrame(snapshot["FACTSALES"]["rows"], columns=snapshot["FACTSALES"]["columns"])
    assert fact["SALE_ID"].nunique() == 24
    assert fact["QUANTITY"].sum() == 108
    assert round(fact["NET_REVENUE_KHR"].sum(), 2) == summary["total_revenue_khr"]
    for dimension, key in (("DIMDATE", "DATE_KEY"), ("DIMBRANCH", "BRANCH_KEY"),
                           ("DIMCUSTOMER", "CUSTOMER_KEY"), ("DIMPRODUCT", "PRODUCT_KEY")):
        rows = pd.DataFrame(snapshot[dimension]["rows"], columns=snapshot[dimension]["columns"])
        assert rows[key].is_unique and fact[key].isin(rows[key]).all()
    sales.loc[0, "sale_date"] = "2027-01-01"
    with pytest.raises(ValueError, match="2027-01"):
        with_riel(sales, tmp_path / "config/monthly_fx.csv")


def test_malformed_price_is_quarantined(tmp_path: Path) -> None:
    settings = load_settings(_temporary_project(tmp_path))
    sales_file = settings.source_directory / "sales.csv"
    sales = pd.read_csv(sales_file, dtype=str, keep_default_na=False)
    sales.loc[sales.sale_id == "S0030", "unit_price"] = "typo12.00"
    sales.to_csv(sales_file, index=False)
    result = run_pipeline(settings, run_id="malformed_price")
    rejected = pd.read_csv(result.processed_directory / "quarantine_sales.csv")
    assert "S0030" in set(rejected.sale_id)


def test_legacy_warehouse_and_processed_sales_can_be_reloaded(tmp_path: Path) -> None:
    settings = load_settings(_temporary_project(tmp_path))
    result = run_pipeline(settings, run_id="migration")
    sales_file = result.processed_directory / "sales.csv"
    sales = pd.read_csv(sales_file).drop(columns=list(KHR_AMOUNTS))
    sales.to_csv(sales_file, index=False)
    with sqlite3.connect(result.warehouse_path) as db:
        for name in KHR_AMOUNTS:
            db.execute(f"ALTER TABLE FactSales DROP COLUMN {name}")
    for _ in range(2):
        load_warehouse(settings, result.processed_directory)
    with sqlite3.connect(result.warehouse_path) as db:
        assert db.execute(
            "SELECT COUNT(*), ROUND(SUM(net_revenue_khr),2) FROM FactSales"
        ).fetchone() == (24, 3374541.07)
