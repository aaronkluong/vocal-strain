from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

from pipeline.db import get_connection
from pipeline.export import RATINGS, REQUIRED_METADATA
from pipeline.paths import DB_PATH
from pipeline.splits import find_split_leakage

QUALITY_FLAGS = (
    "lead_vocal_clear",
    "multiple_singers",
    "instrumental_bleed",
    "separation_artifact",
    "heavy_reverb",
    "heavy_compression",
    "autotune_or_pitch_correction",
    "clipping_or_distortion",
    "background_noise",
    "insufficient_vocal_content",
    "abrupt_phrase_boundary",
    "uncertain_technique",
    "duplicate_or_near_duplicate",
    "wrong_file",
    "other_quality_issue",
)


def build_report(db_path: Path = DB_PATH) -> dict[str, object]:
    with get_connection(db_path) as connection:
        clips = [dict(row) for row in connection.execute("SELECT * FROM clips")]
        reviews = [
            dict(row) for row in connection.execute("SELECT * FROM reviews WHERE active = 1")
        ]
        reviewer_count = connection.execute("SELECT COUNT(*) FROM reviewers").fetchone()[0]
        duplicate_filenames = [
            dict(row)
            for row in connection.execute(
                """SELECT original_filename, COUNT(*) AS count FROM clips
                   GROUP BY original_filename HAVING COUNT(*) > 1"""
            )
        ]
    reviewed_ids = {review["clip_id"] for review in reviews}
    usable_ids = {review["clip_id"] for review in reviews if review["usable_for_training"]}
    distributions = {
        rating: dict(sorted(Counter(review[rating] for review in reviews).items()))
        for rating in RATINGS
    }
    disagreements: list[dict[str, object]] = []
    by_clip: dict[str, list[dict]] = defaultdict(list)
    for review in reviews:
        by_clip[review["clip_id"]].append(review)
    for clip_id, clip_reviews in by_clip.items():
        differences = {
            rating: max(review[rating] for review in clip_reviews)
            - min(review[rating] for review in clip_reviews)
            for rating in RATINGS
        }
        if any(value >= 2 for value in differences.values()):
            disagreements.append({"clip_id": clip_id, "rating_ranges": differences})
    leakage = find_split_leakage(db_path)
    return {
        "counts": {
            "clips": len(clips),
            "reviewed_clips": len(reviewed_ids),
            "unreviewed_clips": len(clips) - len(reviewed_ids),
            "usable_clips": len(usable_ids),
            "rejected_clips": sum(clip["processing_status"] == "rejected" for clip in clips),
            "unique_singers": len({clip["singer_id"] for clip in clips if clip["singer_id"]}),
            "performances": len(
                {clip["performance_id"] for clip in clips if clip["performance_id"]}
            ),
            "reviewers": reviewer_count,
        },
        "label_distributions": distributions,
        "reviewer_confidence": dict(Counter(review["reviewer_confidence"] for review in reviews)),
        "quality_flags": {
            flag: sum(bool(review[flag]) for review in reviews) for flag in QUALITY_FLAGS
        },
        "clips_per_singer": dict(Counter(clip["singer_id"] or "MISSING" for clip in clips)),
        "clips_per_source": dict(Counter(clip["source_type"] or "MISSING" for clip in clips)),
        "clips_per_recording_type": dict(
            Counter(clip["recording_type"] or "MISSING" for clip in clips)
        ),
        "missing_metadata": {
            field: [clip["clip_id"] for clip in clips if not clip[field]]
            for field in REQUIRED_METADATA
        },
        "duplicate_filenames": duplicate_filenames,
        "near_duplicates_flagged": [
            review["clip_id"] for review in reviews if review["duplicate_or_near_duplicate"]
        ],
        "split_counts": dict(Counter(clip["dataset_split"] or "unassigned" for clip in clips)),
        "singer_leakage": leakage["singers"],
        "performance_leakage": leakage["performances"],
        "license_or_consent_problems": [
            clip["clip_id"]
            for clip in clips
            if not clip["license"]
            or clip["consent_status"] not in ("obtained", "not_required", "public_dataset_license")
        ],
        "commercial_use_prohibited": [
            clip["clip_id"] for clip in clips if not clip["commercial_use_allowed"]
        ],
        "review_disagreements": disagreements,
    }


def format_report(report: dict[str, object]) -> str:
    counts = report["counts"]
    lines = ["Dataset validation report", "=" * 25]
    lines.extend(f"{key.replace('_', ' ').title()}: {value}" for key, value in counts.items())
    lines.append(f"Singer leakage groups: {len(report['singer_leakage'])}")
    lines.append(f"Performance leakage groups: {len(report['performance_leakage'])}")
    lines.append(f"License/consent problems: {len(report['license_or_consent_problems'])}")
    lines.append(f"Review disagreements: {len(report['review_disagreements'])}")
    return "\n".join(lines)


def write_json_report(report: dict[str, object], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
