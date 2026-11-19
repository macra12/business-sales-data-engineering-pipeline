"""Pipeline orchestration entry points shared by CLI and Airflow."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .analytics import build_analytics_outputs
from .config import Settings, load_settings
from .extract import ingest_sources
from .logging_config import configure_logging
from .transform import transform_and_validate
from .warehouse import load_warehouse


@dataclass(frozen=True)
class PipelineResult:
    run_id: str
    manifest_path: Path
    processed_directory: Path
    warehouse_path: Path
    dashboard_path: Path


def create_run_id() -> str:
    return datetime.now(UTC).strftime("manual_%Y%m%dT%H%M%SZ")


def run_pipeline(settings: Settings | None = None, run_id: str | None = None) -> PipelineResult:
    active_settings = settings or load_settings()
    configure_logging(active_settings.log_level)
    active_run_id = run_id or create_run_id()
    manifest = ingest_sources(active_settings, active_run_id)
    processed = transform_and_validate(active_settings, manifest)
    warehouse = load_warehouse(active_settings, processed)
    dashboard = build_analytics_outputs(active_settings, warehouse)
    return PipelineResult(active_run_id, manifest, processed, warehouse, dashboard)
