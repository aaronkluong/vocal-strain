from __future__ import annotations

from pathlib import Path

from pipeline.db import get_connection, init_db
from pipeline.paths import RAW_DIR

AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".flac", ".aac", ".ogg"}


def register_raw_audio(raw_dir: Path = RAW_DIR) -> int:
    init_db()
    count = 0
    with get_connection() as con:
        for path in sorted(raw_dir.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in AUDIO_EXTENSIONS:
                continue
            cursor = con.execute(
                """
                INSERT OR IGNORE INTO tracks (source_filename, source_path)
                VALUES (?, ?)
                """,
                (path.name, str(path)),
            )
            count += cursor.rowcount
    return count
