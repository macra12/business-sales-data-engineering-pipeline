"""Extract source files into an immutable, date-partitioned raw data lake."""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import shutil
from datetime import UTC, datetime
from pathlib import Path

from .config import Settings

LOGGER = logging.getLogger(__name__)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _row_count(path: Path) -> int:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return max(sum(1 for _ in csv.reader(stream)) - 1, 0)


def ingest_sources(settings: Settings, run_id: str, ingestion_date: str | None = None) -> Path:
    """Copy each source file to raw storage and write a lineage manifest."""
    settings.ensure_directories()
    date_partition = ingestion_date or datetime.now(UTC).date().isoformat()
    safe_run_id = run_id.replace(":", "-").replace("/", "-").replace("\\", "-")
    files: dict[str, dict[str, str | int]] = {}

    for dataset in settings.required_datasets:
        source = settings.source_directory / f"{dataset}.csv"
        if not source.exists():
            raise FileNotFoundError(f"Required source dataset is missing: {source}")

        target_dir = (
            settings.raw_directory
            / dataset
            / f"ingestion_date={date_partition}"
            / f"run_id={safe_run_id}"
        )
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / source.name
        shutil.copy2(source, target)
        files[dataset] = {
            "source": str(source.relative_to(settings.project_root)),
            "raw_path": str(target.relative_to(settings.project_root)),
            "sha256": _sha256(target),
            "row_count": _row_count(target),
        }
        LOGGER.info("Ingested %s to %s", dataset, target)

    manifest = {
        "run_id": safe_run_id,
        "ingestion_date": date_partition,
        "created_at_utc": datetime.now(UTC).isoformat(),
        "files": files,
    }
    manifest_dir = settings.raw_directory / "_manifests"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = manifest_dir / f"{safe_run_id}.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest_path
