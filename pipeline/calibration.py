from __future__ import annotations

import random
import uuid
from pathlib import Path

from pipeline.db import get_connection
from pipeline.paths import DB_PATH


def create_calibration_batch(
    name: str,
    clip_ids: list[str],
    *,
    db_path: Path = DB_PATH,
    seed: int = 2026,
) -> str:
    if not clip_ids:
        raise ValueError("At least one clip is required")
    batch_id = f"cal-{uuid.uuid4().hex[:12]}"
    first = list(dict.fromkeys(clip_ids))
    repeated = first.copy()
    random.Random(seed).shuffle(repeated)
    with get_connection(db_path) as connection:
        known = {
            row[0]
            for row in connection.execute(
                f"SELECT clip_id FROM clips WHERE clip_id IN ({','.join('?' for _ in first)})",
                first,
            )
        }
        missing = sorted(set(first) - known)
        if missing:
            raise ValueError(f"Unknown clip IDs: {', '.join(missing)}")
        connection.execute(
            "INSERT INTO calibration_batches(batch_id, name) VALUES (?, ?)", (batch_id, name)
        )
        for pass_kind, items in (("first", first), ("repeat", repeated)):
            connection.executemany(
                """INSERT INTO calibration_items(batch_id, clip_id, sequence_number, pass_kind)
                   VALUES (?, ?, ?, ?)""",
                [(batch_id, clip_id, index, pass_kind) for index, clip_id in enumerate(items)],
            )
    return batch_id


def calibration_queue(batch_id: str, pass_kind: str, db_path: Path = DB_PATH) -> list[str]:
    with get_connection(db_path) as connection:
        return [
            row[0]
            for row in connection.execute(
                """SELECT clip_id FROM calibration_items
                   WHERE batch_id = ? AND pass_kind = ? ORDER BY sequence_number""",
                (batch_id, pass_kind),
            )
        ]
