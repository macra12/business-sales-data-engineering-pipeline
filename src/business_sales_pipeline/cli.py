"""Command-line interface for repeatable local runs."""

from __future__ import annotations

import argparse
from pathlib import Path

from .config import load_settings
from .pipeline import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the business sales data pipeline")
    parser.add_argument("--run-id", help="Stable identifier for this pipeline run")
    parser.add_argument(
        "--project-root",
        type=Path,
        help="Repository root; defaults to PIPELINE_PROJECT_ROOT or package location",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    settings = load_settings(args.project_root)
    result = run_pipeline(settings, args.run_id)
    print(f"Pipeline run: {result.run_id}")
    print(f"Warehouse: {result.warehouse_path}")
    print(f"Dashboard: {result.dashboard_path}")
