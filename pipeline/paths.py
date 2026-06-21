from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DB_PATH = Path(os.getenv("VOCAL_PIPELINE_DB", ROOT / "data" / "reviews" / "vocal_reviews.sqlite"))
RAW_DIR = Path(os.getenv("VOCAL_PIPELINE_RAW_DIR", ROOT / "data" / "raw"))
ISOLATED_DIR = Path(os.getenv("VOCAL_PIPELINE_ISOLATED_DIR", ROOT / "data" / "isolated"))
CLIP_DIR = Path(os.getenv("VOCAL_PIPELINE_CLIP_DIR", ROOT / "data" / "clips"))
EXPORT_DIR = Path(os.getenv("VOCAL_PIPELINE_EXPORT_DIR", ROOT / "data" / "exports"))
LABEL_SCHEMA_PATH = ROOT / "pipeline" / "config" / "label_schema.json"


def ensure_dirs() -> None:
    for path in [DB_PATH.parent, RAW_DIR, ISOLATED_DIR, CLIP_DIR, EXPORT_DIR]:
        path.mkdir(parents=True, exist_ok=True)
