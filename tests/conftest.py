from pathlib import Path

import pytest

from pipeline.db import get_connection, init_db


@pytest.fixture
def database(tmp_path: Path) -> Path:
    path = tmp_path / "dataset.sqlite"
    init_db(path)
    return path


def add_clip(
    database: Path,
    clip_id: str = "clip-1",
    singer_id: str | None = "singer-1",
    performance_id: str | None = "performance-1",
    **values: object,
) -> None:
    defaults = {
        "source_type": "self_recording",
        "license": "owned",
        "consent_status": "obtained",
        "commercial_use_allowed": 1,
        "processing_status": "processed",
        "recording_type": "natural_phrase",
    }
    defaults.update(values)
    with get_connection(database) as connection:
        connection.execute(
            """INSERT INTO clips (
                clip_id, singer_id, performance_id, source_type, original_filename,
                original_path, content_sha256, license, consent_status,
                commercial_use_allowed, processing_status, recording_type
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                clip_id,
                singer_id,
                performance_id,
                defaults["source_type"],
                f"{clip_id}.wav",
                f"/originals/{clip_id}.wav",
                f"hash-{clip_id}",
                defaults["license"],
                defaults["consent_status"],
                defaults["commercial_use_allowed"],
                defaults["processing_status"],
                defaults["recording_type"],
            ),
        )
