from __future__ import annotations

import csv
import json
from pathlib import Path

from pipeline.db import get_connection
from pipeline.paths import DB_PATH, MANIFEST_DIR

MANIFEST_SQL = """
SELECT clips.*, reviews.review_id, reviews.reviewer_id, reviews.strain, reviews.nasality,
 reviews.breath_support, reviews.projection, reviews.vocal_focus, reviews.reviewer_confidence,
 reviews.usable_for_training, reviews.lead_vocal_clear, reviews.multiple_singers,
 reviews.instrumental_bleed, reviews.separation_artifact, reviews.heavy_reverb,
 reviews.heavy_compression, reviews.autotune_or_pitch_correction,
 reviews.clipping_or_distortion, reviews.background_noise,
 reviews.insufficient_vocal_content, reviews.abrupt_phrase_boundary,
 reviews.uncertain_technique, reviews.duplicate_or_near_duplicate, reviews.wrong_file,
 reviews.other_quality_issue, reviews.notes, reviews.annotation_schema_version,
 reviews.pass_kind, reviews.created_at AS review_created_at, reviews.updated_at AS review_updated_at
FROM clips LEFT JOIN reviews ON reviews.clip_id = clips.clip_id AND reviews.active = 1
"""

REQUIRED_METADATA = ("singer_id", "performance_id", "source_type", "license", "consent_status")
RATINGS = ("strain", "nasality", "breath_support", "projection", "vocal_focus")


def _conflicting_clip_ids(connection: object) -> set[str]:
    result: set[str] = set()
    for rating in RATINGS:
        rows = connection.execute(
            f"""SELECT clip_id FROM reviews WHERE active = 1 GROUP BY clip_id
                HAVING COUNT(*) > 1 AND MAX({rating}) - MIN({rating}) >= 2"""
        ).fetchall()
        result.update(row[0] for row in rows)
    return result


def manifest_rows(db_path: Path = DB_PATH, category: str = "all") -> list[dict]:
    with get_connection(db_path) as connection:
        rows = [dict(row) for row in connection.execute(MANIFEST_SQL).fetchall()]
        conflicts = _conflicting_clip_ids(connection)
    predicates = {
        "all": lambda row: True,
        "reviewed": lambda row: row["review_id"] is not None,
        "training-eligible": lambda row: (
            row["review_id"] is not None
            and bool(row["usable_for_training"])
            and bool(row["commercial_use_allowed"])
            and row["consent_status"] in ("obtained", "not_required", "public_dataset_license")
            and row["processing_status"] == "processed"
            and all(row[field] for field in REQUIRED_METADATA)
        ),
        "rejected": lambda row: (
            row["processing_status"] == "rejected" or row["usable_for_training"] == 0
        ),
        "missing-metadata": lambda row: any(not row[field] for field in REQUIRED_METADATA),
        "conflicts": lambda row: row["clip_id"] in conflicts,
    }
    if category not in predicates:
        raise ValueError(f"Unknown export category: {category}")
    return [row for row in rows if predicates[category](row)]


def export_dataset(
    fmt: str = "csv",
    category: str = "all",
    *,
    db_path: Path = DB_PATH,
    output_dir: Path = MANIFEST_DIR,
) -> Path:
    if fmt not in {"csv", "jsonl"}:
        raise ValueError("fmt must be csv or jsonl")
    rows = manifest_rows(db_path, category)
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f"{category}.{fmt}"
    if fmt == "jsonl":
        with output.open("w", encoding="utf-8") as file:
            for row in rows:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
    else:
        fieldnames = list(rows[0]) if rows else []
        with output.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            if fieldnames:
                writer.writeheader()
                writer.writerows(rows)
    return output


def export_calibration_ratings(
    fmt: str = "csv", *, db_path: Path = DB_PATH, output_dir: Path = MANIFEST_DIR
) -> Path:
    if fmt not in {"csv", "jsonl"}:
        raise ValueError("fmt must be csv or jsonl")
    with get_connection(db_path) as connection:
        rows = [
            dict(row)
            for row in connection.execute(
                """SELECT review_id, clip_id, reviewer_id, strain, nasality, breath_support,
                   projection, vocal_focus, reviewer_confidence, pass_kind,
                   annotation_schema_version, created_at
                   FROM reviews WHERE pass_kind IN ('first', 'repeat')
                   ORDER BY reviewer_id, clip_id, created_at"""
            )
        ]
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f"calibration-ratings.{fmt}"
    if fmt == "jsonl":
        with output.open("w", encoding="utf-8") as file:
            for row in rows:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
    else:
        fields = list(rows[0]) if rows else []
        with output.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=fields)
            if fields:
                writer.writeheader()
                writer.writerows(rows)
    return output
