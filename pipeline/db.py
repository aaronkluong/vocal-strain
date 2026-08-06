from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from pipeline.paths import DB_PATH, ensure_dirs

DATASET_SCHEMA_VERSION = "2.0.0"
ANNOTATION_GUIDE_VERSION = "1.0.0"
PROCESSING_PIPELINE_VERSION = "1.0.0"

SCHEMA_SQL = f"""
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS clips (
    clip_id TEXT PRIMARY KEY,
    singer_id TEXT,
    performance_id TEXT,
    song_id TEXT,
    source_id TEXT,
    source_track_id TEXT,
    source_name TEXT,
    source_type TEXT CHECK(source_type IS NULL OR source_type IN
        ('public_dataset','freesound','direct_submission','self_recording','existing_archive','other')),
    original_filename TEXT NOT NULL,
    processed_filename TEXT,
    original_path TEXT NOT NULL,
    processed_path TEXT,
    start_sec REAL NOT NULL DEFAULT 0 CHECK(start_sec >= 0),
    end_sec REAL CHECK(end_sec IS NULL OR end_sec >= start_sec),
    duration_sec REAL CHECK(duration_sec IS NULL OR duration_sec >= 0),
    recording_type TEXT CHECK(recording_type IS NULL OR recording_type IN
        ('natural_phrase','sustained_note','scale','exercise','controlled_contrast',
         'phone_recording','isolated_stem','accompanied_singing','other')),
    microphone_type TEXT,
    device_type TEXT,
    genre_or_style TEXT,
    language TEXT,
    accompaniment_type TEXT CHECK(accompaniment_type IS NULL OR accompaniment_type IN
        ('a_cappella','light_accompaniment','full_instrumental','unknown')),
    source_url TEXT,
    uploader_or_creator TEXT,
    license TEXT,
    attribution_text TEXT,
    consent_status TEXT NOT NULL DEFAULT 'unknown'
        CHECK(consent_status IN ('unknown','not_required','obtained','denied','public_dataset_license')),
    commercial_use_allowed INTEGER NOT NULL DEFAULT 0
        CHECK(commercial_use_allowed IN (0,1)),
    download_date TEXT,
    original_format TEXT,
    original_sample_rate INTEGER,
    average_pitch REAL,
    content_sha256 TEXT NOT NULL,
    processing_status TEXT NOT NULL DEFAULT 'pending'
        CHECK(processing_status IN ('pending','processed','rejected','failed')),
    rejection_reason TEXT,
    dataset_split TEXT CHECK(dataset_split IS NULL OR dataset_split IN ('train','validation','test')),
    schema_version TEXT NOT NULL DEFAULT '{DATASET_SCHEMA_VERSION}',
    processing_pipeline_version TEXT NOT NULL DEFAULT '{PROCESSING_PIPELINE_VERSION}',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(content_sha256, start_sec, end_sec)
);

CREATE TABLE IF NOT EXISTS reviewers (
    reviewer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    display_name TEXT NOT NULL UNIQUE,
    experience_level TEXT,
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reviews (
    review_id INTEGER PRIMARY KEY AUTOINCREMENT,
    clip_id TEXT NOT NULL,
    reviewer_id INTEGER NOT NULL,
    strain INTEGER NOT NULL CHECK(strain BETWEEN 0 AND 4),
    nasality INTEGER NOT NULL CHECK(nasality BETWEEN 0 AND 4),
    breath_support INTEGER NOT NULL CHECK(breath_support BETWEEN 0 AND 4),
    projection INTEGER NOT NULL CHECK(projection BETWEEN 0 AND 4),
    vocal_focus INTEGER NOT NULL CHECK(vocal_focus BETWEEN 0 AND 4),
    reviewer_confidence TEXT NOT NULL CHECK(reviewer_confidence IN ('low','medium','high')),
    usable_for_training INTEGER NOT NULL DEFAULT 1 CHECK(usable_for_training IN (0,1)),
    lead_vocal_clear INTEGER NOT NULL DEFAULT 0 CHECK(lead_vocal_clear IN (0,1)),
    multiple_singers INTEGER NOT NULL DEFAULT 0 CHECK(multiple_singers IN (0,1)),
    instrumental_bleed INTEGER NOT NULL DEFAULT 0 CHECK(instrumental_bleed IN (0,1)),
    separation_artifact INTEGER NOT NULL DEFAULT 0 CHECK(separation_artifact IN (0,1)),
    heavy_reverb INTEGER NOT NULL DEFAULT 0 CHECK(heavy_reverb IN (0,1)),
    heavy_compression INTEGER NOT NULL DEFAULT 0 CHECK(heavy_compression IN (0,1)),
    autotune_or_pitch_correction INTEGER NOT NULL DEFAULT 0 CHECK(autotune_or_pitch_correction IN (0,1)),
    clipping_or_distortion INTEGER NOT NULL DEFAULT 0 CHECK(clipping_or_distortion IN (0,1)),
    background_noise INTEGER NOT NULL DEFAULT 0 CHECK(background_noise IN (0,1)),
    insufficient_vocal_content INTEGER NOT NULL DEFAULT 0 CHECK(insufficient_vocal_content IN (0,1)),
    abrupt_phrase_boundary INTEGER NOT NULL DEFAULT 0 CHECK(abrupt_phrase_boundary IN (0,1)),
    uncertain_technique INTEGER NOT NULL DEFAULT 0 CHECK(uncertain_technique IN (0,1)),
    duplicate_or_near_duplicate INTEGER NOT NULL DEFAULT 0 CHECK(duplicate_or_near_duplicate IN (0,1)),
    wrong_file INTEGER NOT NULL DEFAULT 0 CHECK(wrong_file IN (0,1)),
    other_quality_issue INTEGER NOT NULL DEFAULT 0 CHECK(other_quality_issue IN (0,1)),
    notes TEXT NOT NULL DEFAULT '',
    annotation_schema_version TEXT NOT NULL DEFAULT '{ANNOTATION_GUIDE_VERSION}',
    pass_kind TEXT NOT NULL DEFAULT 'first' CHECK(pass_kind IN ('first','repeat')),
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(clip_id) REFERENCES clips(clip_id),
    FOREIGN KEY(reviewer_id) REFERENCES reviewers(reviewer_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS one_active_review
ON reviews(clip_id, reviewer_id, annotation_schema_version) WHERE active = 1;
CREATE INDEX IF NOT EXISTS reviews_reviewer_clip ON reviews(reviewer_id, clip_id);

CREATE TABLE IF NOT EXISTS skips (
    clip_id TEXT NOT NULL,
    reviewer_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(clip_id, reviewer_id),
    FOREIGN KEY(clip_id) REFERENCES clips(clip_id),
    FOREIGN KEY(reviewer_id) REFERENCES reviewers(reviewer_id)
);

CREATE TABLE IF NOT EXISTS calibration_batches (
    batch_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS calibration_items (
    batch_id TEXT NOT NULL,
    clip_id TEXT NOT NULL,
    sequence_number INTEGER NOT NULL,
    pass_kind TEXT NOT NULL CHECK(pass_kind IN ('first','repeat')),
    PRIMARY KEY(batch_id, clip_id, pass_kind),
    FOREIGN KEY(batch_id) REFERENCES calibration_batches(batch_id),
    FOREIGN KEY(clip_id) REFERENCES clips(clip_id)
);

CREATE TABLE IF NOT EXISTS dataset_versions (
    version TEXT PRIMARY KEY,
    annotation_guide_version TEXT NOT NULL,
    processing_pipeline_version TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    notes TEXT NOT NULL DEFAULT ''
);
"""


def connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    ensure_dirs()
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


@contextmanager
def get_connection(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    connection = connect(db_path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db(db_path: Path = DB_PATH) -> None:
    with get_connection(db_path) as connection:
        connection.executescript(SCHEMA_SQL)
        connection.execute(
            """INSERT OR IGNORE INTO dataset_versions
               (version, annotation_guide_version, processing_pipeline_version, notes)
               VALUES (?, ?, ?, ?)""",
            (
                DATASET_SCHEMA_VERSION,
                ANNOTATION_GUIDE_VERSION,
                PROCESSING_PIPELINE_VERSION,
                "Initial modeling-ready dataset schema",
            ),
        )
