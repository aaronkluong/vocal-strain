from __future__ import annotations

from pathlib import Path

from pipeline.audio import ffmpeg_clip, ffprobe_duration_seconds
from pipeline.db import get_connection, init_db
from pipeline.paths import CLIP_DIR


def generate_clips(
    clip_seconds: float = 8.0,
    hop_seconds: float = 6.0,
    prefer_isolated: bool = True,
    max_clips_per_track: int | None = None,
) -> int:
    init_db()
    created = 0
    with get_connection() as con:
        tracks = con.execute("SELECT * FROM tracks ORDER BY id").fetchall()
        for track in tracks:
            source_path = Path(track["isolated_path"] or track["source_path"]) if prefer_isolated else Path(track["source_path"])
            if not source_path.exists():
                continue
            duration = ffprobe_duration_seconds(source_path)
            start = 0.0
            clips_for_track = 0
            while start + 1.0 < duration:
                if max_clips_per_track is not None and clips_for_track >= max_clips_per_track:
                    break
                actual_duration = min(clip_seconds, duration - start)
                clip_name = f"track_{track['id']:05d}_{int(start * 1000):08d}ms.wav"
                clip_path = CLIP_DIR / clip_name
                ffmpeg_clip(source_path, clip_path, start=start, duration=actual_duration)
                end = start + actual_duration
                cursor = con.execute(
                    """
                    INSERT OR IGNORE INTO clips
                    (track_id, clip_filename, clip_path, start_time, end_time, duration, source_type)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        track["id"],
                        clip_name,
                        str(clip_path),
                        start,
                        end,
                        actual_duration,
                        "isolated" if track["isolated_path"] and prefer_isolated else "raw",
                    ),
                )
                created += cursor.rowcount
                clips_for_track += 1
                start += hop_seconds
    return created
