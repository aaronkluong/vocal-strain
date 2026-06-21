from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from pipeline.paths import DB_PATH, ensure_dirs

SCHEMA_SQL = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS tracks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_filename TEXT NOT NULL UNIQUE,
    source_path TEXT NOT NULL,
    isolated_path TEXT,
    artist TEXT,
    song_title TEXT,
    rights_notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS clips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    track_id INTEGER NOT NULL,
    clip_filename TEXT NOT NULL UNIQUE,
    clip_path TEXT NOT NULL,
    start_time REAL NOT NULL,
    end_time REAL NOT NULL,
    duration REAL NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'raw',
    auto_confidence REAL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(track_id) REFERENCES tracks(id)
);

CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clip_id INTEGER NOT NULL UNIQUE,
    reviewer_name TEXT NOT NULL DEFAULT 'expert_1',
    strain INTEGER,
    nasality INTEGER,
    pitch_instability INTEGER,
    breath_support INTEGER,
    projection INTEGER,
    vocal_focus INTEGER,
    separation_quality INTEGER,
    usable_for_training INTEGER NOT NULL DEFAULT 1,
    issue_flags TEXT DEFAULT '',
    expert_comments TEXT DEFAULT '',
    reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(clip_id) REFERENCES clips(id)
);
"""

REVIEW_MIGRATIONS = {
    "projection": "ALTER TABLE reviews ADD COLUMN projection INTEGER",
    "vocal_focus": "ALTER TABLE reviews ADD COLUMN vocal_focus INTEGER",
}


def connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    ensure_dirs()
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    return con


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    con = connect()
    try:
        yield con
        con.commit()
    finally:
        con.close()


def _ensure_review_columns(con: sqlite3.Connection) -> None:
    """Add new review fields when an older local SQLite DB already exists."""
    existing = {row["name"] for row in con.execute("PRAGMA table_info(reviews)").fetchall()}
    for column_name, sql in REVIEW_MIGRATIONS.items():
        if column_name not in existing:
            con.execute(sql)


def init_db() -> None:
    with get_connection() as con:
        con.executescript(SCHEMA_SQL)
        _ensure_review_columns(con)
