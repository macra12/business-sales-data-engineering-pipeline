"""Airflow DAG for the Business Sales Data Engineering Pipeline."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from airflow.decorators import dag, task
from airflow.exceptions import AirflowSkipException
from airflow.operators.python import get_current_context

from business_sales_pipeline.analytics import build_analytics_outputs
from business_sales_pipeline.config import load_settings
from business_sales_pipeline.extract import ingest_sources
from business_sales_pipeline.snowflake_sync import publish_snapshot
from business_sales_pipeline.transform import transform_and_validate
from business_sales_pipeline.warehouse import load_warehouse


@dag(
    dag_id="business_sales_pipeline",
    description="Ingest, validate, transform, load, and report retail sales data",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["final-project", "sales", "etl"],
    default_args={"owner": "data-engineering-team", "retries": 1},
)
def business_sales_pipeline():
    @task
    def ingest() -> str:
        context = get_current_context()
        settings = load_settings()
        return str(ingest_sources(settings, context["run_id"], str(context["ds"])))

    @task
    def validate_and_clean(manifest_path: str) -> str:
        settings = load_settings()
        return str(transform_and_validate(settings, Path(manifest_path)))

    @task
    def load(processed_path: str) -> str:
        settings = load_settings()
        return str(load_warehouse(settings, Path(processed_path)))

    @task
    def publish_report(warehouse_path: str) -> str:
        settings = load_settings()
        return str(build_analytics_outputs(settings, Path(warehouse_path)))

    @task
    def export_snowflake(warehouse_path: str) -> str:
        return publish_snapshot(load_settings())

    @task
    def sync_snowflake(worksheet: str) -> str:
        profile = os.environ.get("SALES_SNOWFLAKE_CONNECTION")
        if not profile:
            raise AirflowSkipException(f"No Snowflake profile configured. Worksheet: {worksheet}")
        import snowflake.connector

        with (
            snowflake.connector.connect(connection_name=profile) as connection,
            open(worksheet, encoding="utf-8") as stream,
        ):
            result = None
            for cursor in connection.execute_stream(stream):
                try:
                    if cursor.description:
                        result = cursor.fetchone()
                finally:
                    cursor.close()
        if result is None or len(result) != 4:
            raise ValueError("Snowflake did not return the warehouse reconciliation totals")
        return str(result)

    warehouse = load(validate_and_clean(ingest()))
    publish_report(warehouse)
    sync_snowflake(export_snowflake(warehouse))


business_sales_pipeline()
