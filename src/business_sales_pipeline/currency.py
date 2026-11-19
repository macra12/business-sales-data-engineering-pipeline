"""Translate sale amounts from THB into KHR using the sale month's reporting rate."""

import csv
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd

KHR_AMOUNTS = ("unit_price_khr", "gross_revenue_khr", "discount_amount_khr", "net_revenue_khr")


def with_riel(sales: pd.DataFrame, rate_path: Path) -> pd.DataFrame:
    with rate_path.open(encoding="utf-8", newline="") as stream:
        rates = {}
        for row in csv.DictReader(stream):
            khr, thb = Decimal(row["khr_per_gbp"]), Decimal(row["thb_per_gbp"])
            if min(khr, thb) <= 0 or row["month"] in rates:
                raise ValueError(f"Invalid exchange rate for {row['month']}")
            rates[row["month"]] = khr / thb
    months = sales["sale_date"].str.slice(0, 7)
    missing = sorted(set(months) - rates.keys())
    if missing:
        raise ValueError(f"Missing monthly exchange rates for {', '.join(missing)} in {rate_path}")
    converted = sales.copy()
    monthly_rates = months.map(rates)
    for amount in ("unit_price", "gross_revenue", "net_revenue"):
        converted[amount + "_khr"] = [
            (Decimal(str(value)) * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            for value, rate in zip(sales[amount], monthly_rates, strict=True)
        ]
    # Keep each converted receipt balanced after rounding.
    converted["discount_amount_khr"] = converted["gross_revenue_khr"] - converted["net_revenue_khr"]
    return converted
