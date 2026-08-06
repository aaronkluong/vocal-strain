from __future__ import annotations

import hashlib
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from pipeline.db import get_connection, init_db
from pipeline.paths import ARCHIVE_DIR, DATABASE_DIR, DB_PATH, LEGACY_DB_PATH, ROOT


def _timestamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def _inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def backup_database(db_path: Path = DB_PATH, backup_dir: Path | None = None) -> Path:
    path = db_path.resolve()
    if not path.exists():
        raise FileNotFoundError(f"Database does not exist: {path}")
    destination_dir = (backup_dir or path.parent / "backups").resolve()
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = destination_dir / f"{path.stem}-{_timestamp()}{path.suffix}"
    shutil.copy2(path, destination)
    return destination


def recreate_database(
    db_path: Path = DB_PATH,
    *,
    confirmed: bool = False,
    dry_run: bool = False,
    create_backup: bool = True,
) -> Path | None:
    path = db_path.resolve()
    if not _inside(path, DATABASE_DIR):
        raise ValueError(f"Refusing database recreation outside {DATABASE_DIR.resolve()}: {path}")
    if not confirmed:
        raise ValueError("Explicit --confirm-delete-database is required")
    if dry_run:
        return None

    backup = backup_database(path) if path.exists() and create_backup else None
    temporary = path.with_name(f".{path.name}.new")
    if temporary.exists():
        temporary.unlink()
    init_db(temporary)
    temporary.replace(path)
    return backup


def migrate_legacy_database(
    legacy_path: Path = LEGACY_DB_PATH,
    destination: Path = DB_PATH,
    *,
    apply: bool = False,
) -> dict[str, int]:
    if not legacy_path.exists():
        raise FileNotFoundError(f"Legacy database does not exist: {legacy_path}")
    if destination.exists():
        raise FileExistsError(f"Destination already exists; refusing overwrite: {destination}")

    with sqlite3.connect(legacy_path) as source:
        source.row_factory = sqlite3.Row
        tracks = source.execute("SELECT * FROM tracks ORDER BY id").fetchall()
        clips = source.execute("SELECT * FROM clips ORDER BY id").fetchall()
        reviews = source.execute("SELECT * FROM reviews ORDER BY id").fetchall()
    summary = {"tracks": len(tracks), "clips": len(clips), "reviews": len(reviews)}
    if not apply:
        return summary

    init_db(destination)
    with get_connection(destination) as target:
        for row in clips:
            clip_path = Path(row["clip_path"])
            digest = (
                hashlib.sha256(clip_path.read_bytes()).hexdigest()
                if clip_path.exists()
                else hashlib.sha256(str(clip_path).encode()).hexdigest()
            )
            target.execute(
                """INSERT INTO clips (
                    clip_id, source_id, source_name, source_type, original_filename,
                    processed_filename, original_path, processed_path, start_sec, end_sec,
                    duration_sec, content_sha256, processing_status
                ) VALUES (?, ?, ?, 'existing_archive', ?, ?, ?, ?, ?, ?, ?, ?, 'processed')""",
                (
                    f"v1-{row['id']}",
                    f"legacy-track-{row['track_id']}",
                    f"Legacy track {row['track_id']}",
                    row["clip_filename"],
                    row["clip_filename"],
                    row["clip_path"],
                    row["clip_path"],
                    row["start_time"],
                    row["end_time"],
                    row["duration"],
                    digest,
                ),
            )
        for row in reviews:
            values = [
                row[name]
                for name in ("strain", "nasality", "breath_support", "projection", "vocal_focus")
            ]
            if any(value is None for value in values):
                continue
            display_name = (row["reviewer_name"] or "legacy_reviewer").strip()
            target.execute(
                "INSERT OR IGNORE INTO reviewers(display_name, experience_level) VALUES (?, 'unknown')",
                (display_name,),
            )
            reviewer_id = target.execute(
                "SELECT reviewer_id FROM reviewers WHERE display_name = ?", (display_name,)
            ).fetchone()[0]
            target.execute(
                """INSERT INTO reviews (
                    clip_id, reviewer_id, strain, nasality, breath_support, projection,
                    vocal_focus, reviewer_confidence, usable_for_training, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'low', ?, ?)""",
                (
                    f"v1-{row['clip_id']}",
                    reviewer_id,
                    *values,
                    row["usable_for_training"],
                    row["expert_comments"] or "",
                ),
            )
    return summary


def archive_legacy_files(
    *, confirmed: bool = False, dry_run: bool = False
) -> list[tuple[Path, Path]]:
    sources = [ROOT / "data" / "clips", ROOT / "data" / "reviews"]
    operations = [(source, ARCHIVE_DIR / source.name) for source in sources if source.exists()]
    if not confirmed:
        raise ValueError("Explicit --confirm-archive is required")
    if dry_run:
        return operations
    for source, destination in operations:
        if destination.exists():
            raise FileExistsError(f"Archive destination exists; refusing overwrite: {destination}")
        shutil.copytree(source, destination)
    return operations
