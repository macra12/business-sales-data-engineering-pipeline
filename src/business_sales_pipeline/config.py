"""Application configuration loaded from the project TOML file."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    project_root: Path
    source_directory: Path
    raw_directory: Path
    processed_directory: Path
    warehouse_path: Path
    dashboard_path: Path
    log_level: str
    maximum_rejected_sales_ratio: float
    required_datasets: tuple[str, ...]

    def ensure_directories(self) -> None:
        for path in (
            self.source_directory,
            self.raw_directory,
            self.processed_directory,
            self.warehouse_path.parent,
            self.dashboard_path.parent,
        ):
            path.mkdir(parents=True, exist_ok=True)


def _absolute(root: Path, configured_path: str) -> Path:
    path = Path(configured_path)
    return path if path.is_absolute() else root / path


def load_settings(project_root: Path | None = None) -> Settings:
    """Load settings while keeping paths portable across local and Airflow runs."""
    environment_root = os.getenv("PIPELINE_PROJECT_ROOT")
    root = project_root or (Path(environment_root).expanduser() if environment_root else None)
    if root is None:
        root = Path(__file__).resolve().parents[2]
    root = root.resolve()

    config_path = root / "config" / "settings.toml"
    with config_path.open("rb") as stream:
        config = tomllib.load(stream)

    pipeline = config["pipeline"]
    quality = config["quality"]
    return Settings(
        project_root=root,
        source_directory=_absolute(root, pipeline["source_directory"]),
        raw_directory=_absolute(root, pipeline["raw_directory"]),
        processed_directory=_absolute(root, pipeline["processed_directory"]),
        warehouse_path=_absolute(root, pipeline["warehouse_path"]),
        dashboard_path=_absolute(root, pipeline["dashboard_path"]),
        log_level=os.getenv("PIPELINE_LOG_LEVEL", pipeline["log_level"]),
        maximum_rejected_sales_ratio=float(quality["maximum_rejected_sales_ratio"]),
        required_datasets=tuple(quality["required_datasets"]),
    )
