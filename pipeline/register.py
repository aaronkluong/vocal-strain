from __future__ import annotations

from pathlib import Path

from pipeline.ingest import ingest_paths
from pipeline.paths import INCOMING_DIR


def register_raw_audio(raw_dir: Path = INCOMING_DIR, *, dry_run: bool = False) -> int:
    """Compatibility wrapper for safe v2 ingestion from the incoming directory."""
    results = ingest_paths([raw_dir], source_type="other", dry_run=dry_run)
    return sum(result.status == "created" for result in results)
