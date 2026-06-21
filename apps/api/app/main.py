from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from apps.api.app.models import ReviewPayload
from pipeline.db import get_connection, init_db
from pipeline.export import export_dataset
from pipeline.paths import LABEL_SCHEMA_PATH

app = FastAPI(title="Vocal Strain Dataset API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/schema/labels")
def label_schema() -> dict:
    return json.loads(LABEL_SCHEMA_PATH.read_text())


@app.get("/tracks")
def list_tracks() -> list[dict]:
    with get_connection() as con:
        rows = con.execute("SELECT * FROM tracks ORDER BY id DESC").fetchall()
        return [dict(row) for row in rows]


@app.get("/clips")
def list_clips(reviewed: bool | None = None, limit: int = 100) -> list[dict]:
    where = ""
    if reviewed is True:
        where = "WHERE reviews.id IS NOT NULL"
    elif reviewed is False:
        where = "WHERE reviews.id IS NULL"

    sql = f"""
    SELECT
        clips.*,
        tracks.source_filename,
        reviews.id AS review_id,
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
        reviews.reviewer_name,
        reviews.reviewed_at
    FROM clips
    LEFT JOIN tracks ON tracks.id = clips.track_id
    LEFT JOIN reviews ON reviews.clip_id = clips.id
    {where}
    ORDER BY clips.id
    LIMIT ?
    """
    with get_connection() as con:
        rows = con.execute(sql, (limit,)).fetchall()
        return [dict(row) for row in rows]


@app.get("/clips/next")
def next_clip() -> dict:
    sql = """
    SELECT clips.*, tracks.source_filename
    FROM clips
    LEFT JOIN tracks ON tracks.id = clips.track_id
    LEFT JOIN reviews ON reviews.clip_id = clips.id
    WHERE reviews.id IS NULL
    ORDER BY clips.id
    LIMIT 1
    """
    with get_connection() as con:
        row = con.execute(sql).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="No unreviewed clips found.")
        return dict(row)


@app.get("/clips/{clip_id}/audio")
def get_clip_audio(clip_id: int) -> FileResponse:
    with get_connection() as con:
        row = con.execute("SELECT clip_path FROM clips WHERE id = ?", (clip_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Clip not found.")
    path = Path(row["clip_path"])
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Audio file missing: {path}")
    return FileResponse(path, media_type="audio/wav", filename=path.name)


@app.post("/clips/{clip_id}/review")
def upsert_review(clip_id: int, payload: ReviewPayload) -> dict:
    with get_connection() as con:
        clip = con.execute("SELECT id FROM clips WHERE id = ?", (clip_id,)).fetchone()
        if clip is None:
            raise HTTPException(status_code=404, detail="Clip not found.")
        con.execute(
            """
            INSERT INTO reviews (
                clip_id, reviewer_name, strain, nasality, pitch_instability, breath_support,
                projection, vocal_focus, separation_quality, usable_for_training, issue_flags, expert_comments, reviewed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(clip_id) DO UPDATE SET
                reviewer_name=excluded.reviewer_name,
                strain=excluded.strain,
                nasality=excluded.nasality,
                pitch_instability=excluded.pitch_instability,
                breath_support=excluded.breath_support,
                projection=excluded.projection,
                vocal_focus=excluded.vocal_focus,
                separation_quality=excluded.separation_quality,
                usable_for_training=excluded.usable_for_training,
                issue_flags=excluded.issue_flags,
                expert_comments=excluded.expert_comments,
                reviewed_at=CURRENT_TIMESTAMP
            """,
            (
                clip_id,
                payload.reviewer_name,
                payload.strain,
                payload.nasality,
                payload.pitch_instability,
                payload.breath_support,
                payload.projection,
                payload.vocal_focus,
                payload.separation_quality,
                int(payload.usable_for_training),
                payload.issue_flags,
                payload.expert_comments,
            ),
        )
    return {"status": "saved", "clip_id": clip_id}


@app.post("/exports/{fmt}")
def create_export(fmt: str) -> dict[str, str]:
    out = export_dataset(fmt)
    return {"path": str(out)}
