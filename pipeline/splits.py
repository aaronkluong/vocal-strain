from __future__ import annotations

import random
from collections import defaultdict
from pathlib import Path

from pipeline.db import get_connection
from pipeline.paths import DB_PATH


def _split_for_position(position: int, total: int) -> str:
    fraction = position / max(total, 1)
    if fraction < 0.70:
        return "train"
    if fraction < 0.85:
        return "validation"
    return "test"


def generate_singer_held_out_splits(
    db_path: Path = DB_PATH, *, seed: int = 2026, regenerate: bool = False
) -> dict[str, object]:
    with get_connection(db_path) as connection:
        rows = connection.execute(
            "SELECT clip_id, singer_id, performance_id, dataset_split FROM clips"
        ).fetchall()
        if any(row["dataset_split"] for row in rows) and not regenerate:
            raise ValueError("Splits already exist; use --regenerate to replace them explicitly")
        missing = [row["clip_id"] for row in rows if not row["singer_id"]]
        groups: dict[str, list[str]] = defaultdict(list)
        for row in rows:
            key = row["singer_id"] or f"missing:{row['performance_id'] or row['clip_id']}"
            groups[key].append(row["clip_id"])
        keys = sorted(groups)
        random.Random(seed).shuffle(keys)
        assignments: dict[str, str] = {}
        for index, key in enumerate(keys):
            split = _split_for_position(index, len(keys))
            for clip_id in groups[key]:
                assignments[clip_id] = split
                connection.execute(
                    "UPDATE clips SET dataset_split = ?, updated_at = CURRENT_TIMESTAMP WHERE clip_id = ?",
                    (split, clip_id),
                )
    return {"assignments": assignments, "missing_singer_ids": missing, "seed": seed}


def find_split_leakage(db_path: Path = DB_PATH) -> dict[str, dict[str, list[str]]]:
    with get_connection(db_path) as connection:
        rows = connection.execute(
            "SELECT clip_id, singer_id, performance_id, dataset_split FROM clips WHERE dataset_split IS NOT NULL"
        ).fetchall()
    leaks: dict[str, dict[str, list[str]]] = {"singers": {}, "performances": {}}
    for column, output_key in (("singer_id", "singers"), ("performance_id", "performances")):
        values: dict[str, set[str]] = defaultdict(set)
        for row in rows:
            if row[column]:
                values[row[column]].add(row["dataset_split"])
        leaks[output_key] = {
            key: sorted(splits) for key, splits in values.items() if len(splits) > 1
        }
    return leaks
