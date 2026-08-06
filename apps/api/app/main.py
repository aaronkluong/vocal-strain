from __future__ import annotations

import json
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from apps.api.app.models import ClipMetadataPayload, ReviewerPayload, ReviewPayload
from pipeline.calibration import calibration_queue
from pipeline.db import get_connection, init_db
from pipeline.export import export_dataset
from pipeline.paths import LABEL_SCHEMA_PATH


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Vocal Dataset API", version="2.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/schema/labels")
def label_schema() -> dict:
    return json.loads(LABEL_SCHEMA_PATH.read_text())


@app.get("/reviewers")
def list_reviewers(active: bool | None = True) -> list[dict]:
    query = "SELECT * FROM reviewers"
    parameters: tuple[int, ...] = ()
    if active is not None:
        query += " WHERE active = ?"
        parameters = (int(active),)
    query += " ORDER BY display_name COLLATE NOCASE"
    with get_connection() as connection:
        return [dict(row) for row in connection.execute(query, parameters)]


@app.post("/reviewers", status_code=201)
def create_reviewer(payload: ReviewerPayload) -> dict:
    with get_connection() as connection:
        try:
            cursor = connection.execute(
                "INSERT INTO reviewers(display_name, experience_level) VALUES (?, ?)",
                (payload.display_name, payload.experience_level),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(
                status_code=409, detail="Reviewer display name already exists"
            ) from exc
        return dict(
            connection.execute(
                "SELECT * FROM reviewers WHERE reviewer_id = ?", (cursor.lastrowid,)
            ).fetchone()
        )


def _clip_query(reviewer_id: int, status: str, limit: int) -> tuple[str, list[object]]:
    where = ""
    if status == "reviewed":
        where = "AND reviews.review_id IS NOT NULL"
    elif status == "unreviewed":
        where = "AND reviews.review_id IS NULL AND skips.clip_id IS NULL"
    elif status == "skipped":
        where = "AND skips.clip_id IS NOT NULL AND reviews.review_id IS NULL"
    elif status == "rejected":
        where = "AND (clips.processing_status = 'rejected' OR reviews.usable_for_training = 0)"
    elif status == "usable":
        where = "AND reviews.usable_for_training = 1"
    elif status != "all":
        raise HTTPException(status_code=400, detail="Unknown clip filter")
    query = f"""
        SELECT clips.*, reviews.*, skips.created_at AS skipped_at
        FROM clips
        LEFT JOIN reviews ON reviews.clip_id = clips.clip_id
          AND reviews.reviewer_id = ? AND reviews.active = 1
        LEFT JOIN skips ON skips.clip_id = clips.clip_id AND skips.reviewer_id = ?
        WHERE 1=1 {where}
        ORDER BY clips.created_at, clips.clip_id LIMIT ?
    """
    return query, [reviewer_id, reviewer_id, limit]


@app.get("/clips")
def list_clips(
    reviewer_id: int = Query(gt=0),
    status: str = "all",
    limit: int = Query(default=5000, ge=1, le=10_000),
) -> list[dict]:
    query, parameters = _clip_query(reviewer_id, status, limit)
    with get_connection() as connection:
        return [dict(row) for row in connection.execute(query, parameters)]


@app.get("/clips/next")
def next_unreviewed_clip(reviewer_id: int = Query(gt=0)) -> dict:
    query, parameters = _clip_query(reviewer_id, "unreviewed", 1)
    with get_connection() as connection:
        row = connection.execute(query, parameters).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="No unreviewed clips")
    return dict(row)


@app.get("/clips/{clip_id}/audio")
def clip_audio(clip_id: str) -> FileResponse:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT processed_path, original_path FROM clips WHERE clip_id = ?", (clip_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Clip not found")
    path = Path(row["processed_path"] or row["original_path"])
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Audio file is missing")
    return FileResponse(path, media_type="audio/wav", filename=path.name)


@app.patch("/clips/{clip_id}/metadata")
def update_metadata(clip_id: str, payload: ClipMetadataPayload) -> dict:
    values = payload.model_dump()
    assignments = ", ".join(f"{name} = ?" for name in values)
    with get_connection() as connection:
        cursor = connection.execute(
            f"UPDATE clips SET {assignments}, updated_at = CURRENT_TIMESTAMP WHERE clip_id = ?",
            [*values.values(), clip_id],
        )
        if not cursor.rowcount:
            raise HTTPException(status_code=404, detail="Clip not found")
        return dict(
            connection.execute("SELECT * FROM clips WHERE clip_id = ?", (clip_id,)).fetchone()
        )


@app.post("/clips/{clip_id}/skip")
def skip_clip(clip_id: str, reviewer_id: int = Query(gt=0)) -> dict[str, str]:
    with get_connection() as connection:
        connection.execute(
            "INSERT OR REPLACE INTO skips(clip_id, reviewer_id) VALUES (?, ?)",
            (clip_id, reviewer_id),
        )
    return {"status": "skipped"}


@app.post("/clips/{clip_id}/review")
def save_review(clip_id: str, payload: ReviewPayload) -> dict[str, object]:
    values = payload.model_dump()
    values.pop("reviewer_id")
    fields = list(values)
    converted = [int(value) if isinstance(value, bool) else value for value in values.values()]
    with get_connection() as connection:
        if (
            connection.execute("SELECT 1 FROM clips WHERE clip_id = ?", (clip_id,)).fetchone()
            is None
        ):
            raise HTTPException(status_code=404, detail="Clip not found")
        if (
            connection.execute(
                "SELECT 1 FROM reviewers WHERE reviewer_id = ? AND active = 1",
                (payload.reviewer_id,),
            ).fetchone()
            is None
        ):
            raise HTTPException(status_code=404, detail="Active reviewer not found")
        existing = connection.execute(
            """SELECT review_id FROM reviews WHERE clip_id = ? AND reviewer_id = ?
               AND annotation_schema_version = ? AND active = 1""",
            (clip_id, payload.reviewer_id, payload.annotation_schema_version),
        ).fetchone()
        if existing and payload.pass_kind == "first":
            assignments = ", ".join(f"{field} = ?" for field in fields)
            connection.execute(
                f"UPDATE reviews SET {assignments}, updated_at = CURRENT_TIMESTAMP WHERE review_id = ?",
                [*converted, existing["review_id"]],
            )
            review_id = existing["review_id"]
        else:
            if existing:
                connection.execute(
                    "UPDATE reviews SET active = 0 WHERE review_id = ?", (existing["review_id"],)
                )
            placeholders = ", ".join("?" for _ in range(len(fields) + 2))
            cursor = connection.execute(
                f"INSERT INTO reviews(clip_id, reviewer_id, {', '.join(fields)}) VALUES ({placeholders})",
                [clip_id, payload.reviewer_id, *converted],
            )
            review_id = cursor.lastrowid
        connection.execute(
            "DELETE FROM skips WHERE clip_id = ? AND reviewer_id = ?",
            (clip_id, payload.reviewer_id),
        )
    return {
        "status": "saved",
        "review_id": review_id,
        "updated": existing is not None and payload.pass_kind == "first",
    }


@app.get("/calibration/{batch_id}/{pass_kind}")
def get_calibration_queue(batch_id: str, pass_kind: str) -> list[dict]:
    if pass_kind not in ("first", "repeat"):
        raise HTTPException(status_code=400, detail="pass_kind must be first or repeat")
    clip_ids = calibration_queue(batch_id, pass_kind)
    with get_connection() as connection:
        return [
            dict(connection.execute("SELECT * FROM clips WHERE clip_id = ?", (clip_id,)).fetchone())
            for clip_id in clip_ids
        ]


@app.post("/exports/{category}/{fmt}")
def create_export(category: str, fmt: str) -> dict[str, str]:
    try:
        output = export_dataset(fmt, category)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"path": str(output)}
