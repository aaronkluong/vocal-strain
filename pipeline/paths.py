from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
ARCHIVE_DIR = DATA_DIR / "archive_v1"
INCOMING_DIR = Path(os.getenv("VOCAL_PIPELINE_INCOMING_DIR", DATA_DIR / "incoming"))
ORIGINALS_DIR = Path(os.getenv("VOCAL_PIPELINE_ORIGINALS_DIR", DATA_DIR / "originals"))
PROCESSED_DIR = Path(os.getenv("VOCAL_PIPELINE_PROCESSED_DIR", DATA_DIR / "processed"))
REJECTED_DIR = DATA_DIR / "rejected"
MANIFEST_DIR = Path(os.getenv("VOCAL_PIPELINE_MANIFEST_DIR", DATA_DIR / "manifests"))
DATABASE_DIR = DATA_DIR / "databases"
DB_PATH = Path(os.getenv("VOCAL_PIPELINE_DB", DATABASE_DIR / "dataset_v2.sqlite"))

# Legacy locations remain readable for explicit migration/archive tooling only.
LEGACY_DB_PATH = DATA_DIR / "reviews" / "vocal_reviews.sqlite"
RAW_DIR = DATA_DIR / "raw"
ISOLATED_DIR = DATA_DIR / "isolated"
CLIP_DIR = DATA_DIR / "clips"
EXPORT_DIR = Path(os.getenv("VOCAL_PIPELINE_EXPORT_DIR", MANIFEST_DIR))
LABEL_SCHEMA_PATH = ROOT / "pipeline" / "config" / "label_schema.json"


def ensure_dirs() -> None:
    for path in (
        ARCHIVE_DIR,
        INCOMING_DIR,
        ORIGINALS_DIR,
        PROCESSED_DIR,
        REJECTED_DIR,
        MANIFEST_DIR,
        DATABASE_DIR,
    ):
        path.mkdir(parents=True, exist_ok=True)
