from __future__ import annotations

import hashlib
import shutil
from dataclasses import dataclass
from pathlib import Path

from pipeline.audio import create_processed_wav, measure_audio_levels, probe_audio
from pipeline.db import PROCESSING_PIPELINE_VERSION, get_connection, init_db
from pipeline.paths import DB_PATH, ORIGINALS_DIR, PROCESSED_DIR

SUPPORTED_EXTENSIONS = {".wav", ".flac", ".mp3", ".m4a", ".aac"}


@dataclass(frozen=True)
class IngestResult:
    source: Path
    clip_id: str
    status: str
    message: str


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ingest_file(
    source: Path,
    *,
    db_path: Path = DB_PATH,
    originals_dir: Path = ORIGINALS_DIR,
    processed_dir: Path = PROCESSED_DIR,
    source_type: str = "other",
    singer_id: str | None = None,
    performance_id: str | None = None,
    consent_status: str = "unknown",
    commercial_use_allowed: bool = False,
    dry_run: bool = False,
    silence_threshold_db: float = -55.0,
) -> IngestResult:
    source = source.resolve()
    if source.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported audio type: {source.suffix}")
    if not source.is_file():
        raise FileNotFoundError(source)
    if singer_id and any(character.isspace() for character in singer_id):
        raise ValueError(
            "singer_id must be a pseudonymous identifier without spaces, not a real name"
        )
    if consent_status != "obtained":
        commercial_use_allowed = False

    digest = sha256_file(source)
    clip_id = f"clip-{digest[:20]}"
    probe = probe_audio(source)
    levels = measure_audio_levels(source)
    if probe["duration"] <= 0.05 or levels.get("mean_volume", -1000) < silence_threshold_db:
        return IngestResult(source, clip_id, "rejected", "Audio is empty or nearly silent")

    if db_path.exists():
        with get_connection(db_path) as connection:
            existing = connection.execute(
                "SELECT clip_id FROM clips WHERE content_sha256 = ? AND start_sec = 0", (digest,)
            ).fetchone()
        if existing:
            return IngestResult(source, existing["clip_id"], "duplicate", "Already ingested")

    original_path = originals_dir / f"{clip_id}{source.suffix.lower()}"
    processed_path = processed_dir / f"{clip_id}.wav"
    clipping_detected = levels.get("max_volume", -1000) >= -0.1
    if dry_run:
        message = f"Would copy to {original_path} and create {processed_path}"
        if clipping_detected:
            message += "; clipping detected"
        return IngestResult(source, clip_id, "dry-run", message)

    init_db(db_path)
    originals_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)
    if not original_path.exists():
        shutil.copy2(source, original_path)
    if not processed_path.exists():
        create_processed_wav(original_path, processed_path)
    processed_probe = probe_audio(processed_path)
    with get_connection(db_path) as connection:
        connection.execute(
            """INSERT OR IGNORE INTO clips (
                clip_id, singer_id, performance_id, source_type, original_filename,
                processed_filename, original_path, processed_path, start_sec, end_sec,
                duration_sec, consent_status, commercial_use_allowed, original_format,
                original_sample_rate, content_sha256, processing_status,
                processing_pipeline_version
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, 'processed', ?)""",
            (
                clip_id,
                singer_id,
                performance_id,
                source_type,
                source.name,
                processed_path.name,
                str(original_path),
                str(processed_path),
                probe["duration"],
                processed_probe["duration"],
                consent_status,
                int(commercial_use_allowed),
                source.suffix.lower().lstrip("."),
                probe["sample_rate"],
                digest,
                PROCESSING_PIPELINE_VERSION,
            ),
        )
    message = "Ingested without normalization"
    if clipping_detected:
        message += "; source may contain clipping"
    return IngestResult(source, clip_id, "created", message)


def ingest_paths(paths: list[Path], **kwargs: object) -> list[IngestResult]:
    files: list[Path] = []
    for path in paths:
        files.extend(
            candidate
            for candidate in (path.rglob("*") if path.is_dir() else [path])
            if candidate.is_file() and candidate.suffix.lower() in SUPPORTED_EXTENSIONS
        )
    return [ingest_file(path, **kwargs) for path in sorted(set(files))]
