from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from pipeline.db import get_connection, init_db
from pipeline.paths import EXPORT_DIR

EXPORT_SQL = """
SELECT
    clips.id AS clip_id,
    clips.clip_filename,
    clips.clip_path,
    clips.start_time,
    clips.end_time,
    clips.duration,
    clips.source_type,
    clips.auto_confidence,
    tracks.id AS track_id,
    tracks.source_filename,
    tracks.artist,
    tracks.song_title,
    reviews.reviewer_name,
    reviews.strain,
    reviews.nasality,
    reviews.pitch_instability,
    reviews.breath_support,
    reviews.projection,
    reviews.vocal_focus,
    reviews.separation_quality,
    reviews.usable_for_training,
    reviews.issue_flags,
    reviews.expert_comments,
    reviews.reviewed_at
FROM clips
LEFT JOIN tracks ON tracks.id = clips.track_id
LEFT JOIN reviews ON reviews.clip_id = clips.id
ORDER BY clips.id
"""


def export_dataset(fmt: str = "csv") -> Path:
    init_db()
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    with get_connection() as con:
        rows = [dict(row) for row in con.execute(EXPORT_SQL).fetchall()]

    if fmt == "csv":
        out = EXPORT_DIR / "vocal_reviews.csv"
        pd.DataFrame(rows).to_csv(out, index=False)
        return out
    if fmt == "jsonl":
        out = EXPORT_DIR / "vocal_reviews.jsonl"
        with out.open("w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return out
    raise ValueError("fmt must be csv or jsonl")
