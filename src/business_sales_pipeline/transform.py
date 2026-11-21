"""Data cleaning, validation, conformance, and quality reporting."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from .config import Settings
from .currency import with_riel

LOGGER = logging.getLogger(__name__)


@dataclass
class QualityTracker:
    checks: list[dict[str, Any]] = field(default_factory=list)

    def record(
        self,
        dataset: str,
        check: str,
        affected_rows: int,
        action: str,
        severity: str = "warning",
    ) -> None:
        self.checks.append(
            {
                "dataset": dataset,
                "check": check,
                "affected_rows": int(affected_rows),
                "action": action,
                "severity": severity,
                "status": "passed" if affected_rows == 0 else "handled",
            }
        )


CATEGORY_MAP = {
    "electronic": "Electronics",
    "electronics": "Electronics",
    "furniture": "Furniture",
    "office furniture": "Furniture",
    "stationary": "Stationery",
    "stationery": "Stationery",
    "lifestyle": "Lifestyle",
}

SEGMENT_MAP = {
    "consumer": "Consumer",
    "small business": "Small Business",
    "smb": "Small Business",
    "corporate": "Corporate",
}

PAYMENT_MAP = {
    "card": "Card",
    "cash": "Cash",
    "qr": "QR",
    "bank transfer": "Bank Transfer",
}


def _clean_text(series: pd.Series) -> pd.Series:
    return series.astype("string").str.strip().str.replace(r"\s+", " ", regex=True)


def _numeric(series: pd.Series) -> pd.Series:
    cleaned = series.astype("string").str.strip().str.replace(r"^[$฿]\s*", "", regex=True)
    valid = cleaned.str.fullmatch(r"[+-]?(?:(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d*)?|\.\d+)")
    return pd.to_numeric(cleaned.where(valid).str.replace(",", "", regex=False), errors="coerce")


def _discount(value: Any) -> float | None:
    if pd.isna(value) or str(value).strip() == "":
        return 0.0
    text = str(value).strip()
    try:
        number = float(text.removesuffix("%").strip())
    except ValueError:
        return None
    return number / 100 if text.endswith("%") else number


def _sale_date(value: Any) -> pd.Timestamp | pd.NaT:
    text = str(value).strip()
    for format_string in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            return pd.Timestamp(datetime.strptime(text, format_string).date())
        except ValueError:
            continue
    return pd.NaT


def _read_manifest(
    settings: Settings,
    manifest_path: Path,
) -> tuple[dict[str, Any], dict[str, pd.DataFrame]]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    frames = {
        dataset: pd.read_csv(settings.project_root / metadata["raw_path"], dtype="string")
        for dataset, metadata in manifest["files"].items()
    }
    return manifest, frames


def _clean_products(frame: pd.DataFrame, quality: QualityTracker) -> pd.DataFrame:
    data = frame.copy()
    data["product_id"] = _clean_text(data["product_id"]).str.upper()
    data["product_name"] = _clean_text(data["product_name"])
    data["category"] = _clean_text(data["category"]).str.lower().map(CATEGORY_MAP).fillna("Other")
    data["list_price"] = _numeric(data["list_price"])

    duplicate = data.duplicated("product_id", keep="first")
    quality.record("products", "duplicate product_id", duplicate.sum(), "kept first record")
    data = data.loc[~duplicate].copy()
    invalid = (
        data["product_id"].isna() | data["product_name"].isna()
        | ~data["list_price"].gt(0).fillna(False)
    )
    quality.record(
        "products",
        "required fields and positive list_price",
        invalid.sum(),
        "removed invalid products",
    )
    return data.loc[~invalid].reset_index(drop=True)


def _clean_customers(frame: pd.DataFrame, quality: QualityTracker) -> pd.DataFrame:
    data = frame.copy()
    data["customer_id"] = _clean_text(data["customer_id"]).str.upper()
    data["customer_name"] = _clean_text(data["customer_name"]).fillna("Unknown")
    data["email"] = _clean_text(data["email"]).str.lower()
    data["segment"] = _clean_text(data["segment"]).str.lower().map(SEGMENT_MAP).fillna("Consumer")

    missing_id = data["customer_id"].isna() | data["customer_id"].eq("")
    quality.record(
        "customers",
        "required customer_id",
        missing_id.sum(),
        "removed unidentified source records",
    )
    data = data.loc[~missing_id].copy()
    duplicate = data.duplicated("customer_id", keep="first")
    quality.record("customers", "duplicate customer_id", duplicate.sum(), "kept first record")
    data = data.loc[~duplicate].copy()
    unknown = pd.DataFrame(
        [
            {
                "customer_id": "CUST_UNKNOWN",
                "customer_name": "Unknown Customer",
                "email": "",
                "segment": "Unknown",
            }
        ]
    )
    return pd.concat([unknown, data], ignore_index=True)


def _clean_branches(frame: pd.DataFrame, quality: QualityTracker) -> pd.DataFrame:
    data = frame.copy()
    data["branch_id"] = _clean_text(data["branch_id"]).str.upper()
    data["branch_name"] = _clean_text(data["branch_name"]).str.title()
    data["city"] = _clean_text(data["city"]).str.title()
    data["region"] = _clean_text(data["region"]).str.title().replace({"North East": "Northeast"})

    duplicate = data.duplicated("branch_id", keep="first")
    quality.record("branches", "duplicate branch_id", duplicate.sum(), "kept first record")
    data = data.loc[~duplicate].copy()
    invalid = data[["branch_id", "branch_name", "city", "region"]].isna().any(axis=1)
    quality.record(
        "branches",
        "required branch fields",
        invalid.sum(),
        "removed incomplete branches",
    )
    return data.loc[~invalid].reset_index(drop=True)


def _clean_sales(
    frame: pd.DataFrame,
    products: pd.DataFrame,
    customers: pd.DataFrame,
    branches: pd.DataFrame,
    quality: QualityTracker,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    data = frame.copy()
    for column in ("sale_id", "product_id", "customer_id", "branch_id"):
        data[column] = _clean_text(data[column]).str.upper()

    duplicate = data.duplicated("sale_id", keep="first")
    quality.record("sales", "duplicate sale_id", duplicate.sum(), "kept first transaction")
    data = data.loc[~duplicate].copy()
    data["sale_date"] = data["sale_date"].map(_sale_date)
    data["quantity"] = _numeric(data["quantity"])
    price_was_missing = data["unit_price"].fillna("").str.strip().eq("")
    data["unit_price"] = _numeric(data["unit_price"])
    data["discount_rate"] = data["discount"].map(_discount)
    data["payment_method"] = (
        _clean_text(data["payment_method"]).str.lower().map(PAYMENT_MAP).fillna("Other")
    )
    data["customer_id"] = data["customer_id"].fillna("CUST_UNKNOWN").replace("", "CUST_UNKNOWN")

    product_prices = products.set_index("product_id")["list_price"]
    missing_price = price_was_missing & data["product_id"].isin(product_prices.index)
    data.loc[missing_price, "unit_price"] = data.loc[
        missing_price, "product_id"
    ].map(product_prices)
    quality.record("sales", "missing unit_price", missing_price.sum(), "imputed product list_price")

    known_products = set(products["product_id"])
    known_customers = set(customers["customer_id"])
    known_branches = set(branches["branch_id"])
    reasons = pd.Series("", index=data.index, dtype="string")

    rules = {
        "invalid sale date": data["sale_date"].isna(),
        "quantity must be a positive integer": data["quantity"].isna()
        | data["quantity"].le(0)
        | data["quantity"].mod(1).ne(0),
        "unit price must be positive": data["unit_price"].isna() | data["unit_price"].le(0),
        "discount must be between 0 and 1": data["discount_rate"].isna()
        | data["discount_rate"].lt(0)
        | data["discount_rate"].gt(1),
        "unknown product": ~data["product_id"].isin(known_products),
        "unknown customer": ~data["customer_id"].isin(known_customers),
        "unknown branch": ~data["branch_id"].isin(known_branches),
    }
    for reason, mask in rules.items():
        quality.record("sales", reason, mask.sum(), "quarantined transaction", "error")
        existing_reasons = reasons.loc[mask]
        separator = existing_reasons.where(existing_reasons.eq(""), existing_reasons + "; ")
        reasons.loc[mask] = separator + reason

    rejected = data.loc[reasons.ne("")].copy()
    rejected["rejection_reason"] = reasons.loc[reasons.ne("")]
    clean = data.loc[reasons.eq("")].copy()
    clean["quantity"] = clean["quantity"].astype("int64")
    clean["gross_revenue"] = (clean["quantity"] * clean["unit_price"]).round(2)
    clean["discount_amount"] = (clean["gross_revenue"] * clean["discount_rate"]).round(2)
    clean["net_revenue"] = (clean["gross_revenue"] - clean["discount_amount"]).round(2)
    clean["sale_date"] = clean["sale_date"].dt.strftime("%Y-%m-%d")
    clean = clean.drop(columns=["discount"])
    return clean.reset_index(drop=True), rejected.reset_index(drop=True)


def transform_and_validate(settings: Settings, manifest_path: Path) -> Path:
    """Clean all datasets, quarantine invalid sales, and save a quality report."""
    manifest, frames = _read_manifest(settings, manifest_path)
    quality = QualityTracker()
    products = _clean_products(frames["products"], quality)
    customers = _clean_customers(frames["customers"], quality)
    branches = _clean_branches(frames["branches"], quality)
    sales, rejected = _clean_sales(frames["sales"], products, customers, branches, quality)

    sales = with_riel(sales, settings.project_root / "config" / "monthly_fx.csv")
    input_sales = len(frames["sales"])
    rejected_ratio = len(rejected) / input_sales if input_sales else 0.0
    status = "passed" if rejected_ratio <= settings.maximum_rejected_sales_ratio else "failed"
    report = {
        "run_id": manifest["run_id"],
        "created_at_utc": datetime.now(UTC).isoformat(),
        "status": status,
        "metrics": {
            "input_sales_rows": input_sales,
            "accepted_sales_rows": len(sales),
            "rejected_sales_rows": len(rejected),
            "rejected_sales_ratio": round(rejected_ratio, 4),
            "maximum_rejected_sales_ratio": settings.maximum_rejected_sales_ratio,
        },
        "checks": quality.checks,
    }

    output_dir = settings.processed_directory / f"run_id={manifest['run_id']}"
    output_dir.mkdir(parents=True, exist_ok=True)
    products.to_csv(output_dir / "products.csv", index=False)
    customers.to_csv(output_dir / "customers.csv", index=False)
    branches.to_csv(output_dir / "branches.csv", index=False)
    sales.to_csv(output_dir / "sales.csv", index=False)
    rejected.to_csv(output_dir / "quarantine_sales.csv", index=False)
    (output_dir / "quality_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    LOGGER.info("Accepted %s sales and quarantined %s", len(sales), len(rejected))

    if status == "failed":
        raise ValueError(
            f"Rejected sales ratio {rejected_ratio:.2%} exceeds "
            f"the configured limit {settings.maximum_rejected_sales_ratio:.2%}"
        )
    return output_dir
