from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from pipeline.audio import create_processed_wav, measure_audio_levels, probe_audio
from pipeline.db import PROCESSING_PIPELINE_VERSION, get_connection, init_db
from pipeline.ingest import sha256_file
from pipeline.paths import DB_PATH, PROCESSED_DIR


@dataclass(frozen=True)
class ClipPlan:
    clip_id: str
    start_sec: float
    end_sec: float
    mean_volume_db: float
    write: bool
    reason: str


def plan_clips(
    input_path: Path,
    parent_hash: str,
    *,
    start_sec: float = 0,
    end_sec: float | None = None,
    clip_length: float = 10,
    overlap: float = 0,
    minimum_mean_volume_db: float = -55,
) -> list[ClipPlan]:
    if not 8 <= clip_length <= 15:
        raise ValueError("clip_length must be between 8 and 15 seconds")
    if overlap < 0 or overlap >= clip_length:
        raise ValueError("overlap must be at least 0 and less than clip_length")
    duration = float(probe_audio(input_path)["duration"])
    stop = min(end_sec if end_sec is not None else duration, duration)
    if start_sec < 0 or stop <= start_sec:
        raise ValueError("Invalid start/end timestamps")
    plans: list[ClipPlan] = []
    cursor = start_sec
    while cursor < stop:
        segment_end = min(cursor + clip_length, stop)
        if segment_end - cursor < 1:
            break
        identity = f"{parent_hash}:{cursor:.3f}:{segment_end:.3f}"
        clip_id = f"clip-{hashlib.sha256(identity.encode()).hexdigest()[:20]}"
        levels = measure_audio_levels(input_path, cursor, segment_end - cursor)
        mean_volume = levels.get("mean_volume", -1000)
        write = mean_volume >= minimum_mean_volume_db
        plans.append(
            ClipPlan(
                clip_id,
                cursor,
                segment_end,
                mean_volume,
                write,
                "vocal/audio content detected" if write else "below vocal-content threshold",
            )
        )
        cursor += clip_length - overlap
    return plans


def create_clips(
    parent_clip_id: str,
    *,
    db_path: Path = DB_PATH,
    processed_dir: Path = PROCESSED_DIR,
    dry_run: bool = True,
    trim_silence: bool = False,
    silence_threshold_db: float = -45,
    minimum_silence_duration: float = 0.2,
    **plan_options: float,
) -> list[ClipPlan]:
    if not db_path.exists():
        raise FileNotFoundError(f"Database does not exist: {db_path}")
    with get_connection(db_path) as connection:
        parent = connection.execute(
            "SELECT * FROM clips WHERE clip_id = ?", (parent_clip_id,)
        ).fetchone()
    if parent is None:
        raise ValueError(f"Unknown parent clip: {parent_clip_id}")
    input_path = Path(parent["processed_path"] or parent["original_path"])
    plans = plan_clips(input_path, parent["content_sha256"], **plan_options)
    if dry_run:
        return plans

    init_db(db_path)
    processed_dir.mkdir(parents=True, exist_ok=True)
    with get_connection(db_path) as connection:
        for plan in plans:
            if not plan.write:
                continue
            output_path = processed_dir / f"{plan.clip_id}.wav"
            if not output_path.exists():
                create_processed_wav(
                    input_path,
                    output_path,
                    start=plan.start_sec,
                    duration=plan.end_sec - plan.start_sec,
                    trim_silence=trim_silence,
                    silence_threshold_db=silence_threshold_db,
                    minimum_silence_duration=minimum_silence_duration,
                )
            output_probe = probe_audio(output_path)
            connection.execute(
                """INSERT OR IGNORE INTO clips (
                    clip_id, singer_id, performance_id, song_id, source_id, source_name,
                    source_type, original_filename, processed_filename, original_path,
                    processed_path, start_sec, end_sec, duration_sec, recording_type,
                    microphone_type, device_type, genre_or_style, language,
                    accompaniment_type, source_url, uploader_or_creator, license,
                    attribution_text, consent_status, commercial_use_allowed, download_date,
                    original_format, original_sample_rate, content_sha256, processing_status,
                    processing_pipeline_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'processed', ?)""",
                (
                    plan.clip_id,
                    parent["singer_id"],
                    parent["performance_id"],
                    parent["song_id"],
                    parent["source_id"],
                    parent["source_name"],
                    parent["source_type"],
                    parent["original_filename"],
                    output_path.name,
                    parent["original_path"],
                    str(output_path),
                    plan.start_sec,
                    plan.end_sec,
                    output_probe["duration"],
                    parent["recording_type"],
                    parent["microphone_type"],
                    parent["device_type"],
                    parent["genre_or_style"],
                    parent["language"],
                    parent["accompaniment_type"],
                    parent["source_url"],
                    parent["uploader_or_creator"],
                    parent["license"],
                    parent["attribution_text"],
                    parent["consent_status"],
                    parent["commercial_use_allowed"],
                    parent["download_date"],
                    "wav",
                    16000,
                    sha256_file(output_path),
                    PROCESSING_PIPELINE_VERSION,
                ),
            )
    return plans
