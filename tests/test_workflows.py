from __future__ import annotations

from pathlib import Path

import pytest

import apps.api.app.main as api
import pipeline.ingest as ingest_module
import pipeline.safety as safety_module
from apps.api.app.models import ReviewerPayload, ReviewPayload
from pipeline.calibration import calibration_queue, create_calibration_batch
from pipeline.db import get_connection
from pipeline.export import export_dataset, manifest_rows
from pipeline.ingest import ingest_file
from pipeline.safety import backup_database, recreate_database
from pipeline.splits import find_split_leakage, generate_singer_held_out_splits
from pipeline.validate import build_report
from tests.conftest import add_clip


def review_payload(reviewer_id: int = 1, strain: int = 2) -> ReviewPayload:
    return ReviewPayload(
        reviewer_id=reviewer_id,
        strain=strain,
        nasality=1,
        breath_support=3,
        projection=2,
        vocal_focus=4,
        reviewer_confidence="medium",
    )


def test_resume_and_edit_existing_review(database: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    add_clip(database, "clip-1")
    add_clip(database, "clip-2", performance_id="performance-2")
    monkeypatch.setattr(api, "get_connection", lambda: get_connection(database))
    reviewer = api.create_reviewer(ReviewerPayload(display_name="Reviewer A"))
    api.save_review("clip-1", review_payload(reviewer["reviewer_id"], strain=1))
    result = api.save_review("clip-1", review_payload(reviewer["reviewer_id"], strain=4))
    assert result["updated"] is True
    with get_connection(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM reviews").fetchone()[0] == 1
        assert connection.execute("SELECT strain FROM reviews").fetchone()[0] == 4
        query, parameters = api._clip_query(reviewer["reviewer_id"], "unreviewed", 1)
        assert connection.execute(query, parameters).fetchone()["clip_id"] == "clip-2"


def test_ingestion_dry_run_and_idempotency(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = tmp_path / "input.wav"
    source.write_bytes(b"unchanged source audio")
    database = tmp_path / "dataset.sqlite"
    originals = tmp_path / "originals"
    processed = tmp_path / "processed"
    monkeypatch.setattr(
        ingest_module,
        "probe_audio",
        lambda path: {"duration": 10.0, "sample_rate": 44100, "channels": 1, "format": "wav"},
    )
    monkeypatch.setattr(
        ingest_module,
        "measure_audio_levels",
        lambda path: {"mean_volume": -20.0, "max_volume": -1.0},
    )
    monkeypatch.setattr(
        ingest_module,
        "create_processed_wav",
        lambda source_path, output_path: output_path.write_bytes(b"processed"),
    )
    dry = ingest_file(
        source, db_path=database, originals_dir=originals, processed_dir=processed, dry_run=True
    )
    assert dry.status == "dry-run"
    assert (
        not database.exists()
        and not originals.exists()
        and source.read_bytes() == b"unchanged source audio"
    )
    first = ingest_file(source, db_path=database, originals_dir=originals, processed_dir=processed)
    second = ingest_file(source, db_path=database, originals_dir=originals, processed_dir=processed)
    assert first.status == "created" and second.status == "duplicate"
    assert source.read_bytes() == b"unchanged source audio"


def test_split_reproducibility_and_no_leakage(database: Path) -> None:
    for index in range(10):
        add_clip(database, f"clip-{index}-a", f"singer-{index}", f"performance-{index}")
        add_clip(database, f"clip-{index}-b", f"singer-{index}", f"performance-{index}")
    first = generate_singer_held_out_splits(database, seed=44)["assignments"]
    second = generate_singer_held_out_splits(database, seed=44, regenerate=True)["assignments"]
    assert first == second
    assert find_split_leakage(database) == {"singers": {}, "performances": {}}


def test_missing_singer_ids_are_reported(database: Path) -> None:
    add_clip(database, singer_id=None)
    result = generate_singer_held_out_splits(database)
    assert result["missing_singer_ids"] == ["clip-1"]


def test_manifest_categories_and_validation_report(database: Path, tmp_path: Path) -> None:
    add_clip(database, "eligible")
    add_clip(database, "blocked", consent_status="unknown", commercial_use_allowed=0, license=None)
    with get_connection(database) as connection:
        connection.execute("INSERT INTO reviewers(display_name) VALUES ('A')")
        for clip_id in ("eligible", "blocked"):
            connection.execute(
                """INSERT INTO reviews
                   (clip_id, reviewer_id, strain, nasality, breath_support, projection,
                    vocal_focus, reviewer_confidence, usable_for_training, background_noise)
                   VALUES (?, 1, 1, 2, 3, 2, 1, 'high', 1, 0)""",
                (clip_id,),
            )
    assert [row["clip_id"] for row in manifest_rows(database, "training-eligible")] == ["eligible"]
    assert [row["clip_id"] for row in manifest_rows(database, "missing-metadata")] == ["blocked"]
    output = export_dataset("jsonl", "reviewed", db_path=database, output_dir=tmp_path / "exports")
    assert output.exists() and len(output.read_text().splitlines()) == 2
    report = build_report(database)
    assert report["counts"]["reviewed_clips"] == 2
    assert report["license_or_consent_problems"] == ["blocked"]
    assert "blocked" in report["commercial_use_prohibited"]


def test_backup_and_recreation_safeguards(
    database: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    audio = tmp_path / "original.wav"
    audio.write_bytes(b"must remain")
    backup = backup_database(database, tmp_path / "backups")
    assert backup.exists()
    outside = tmp_path / "outside.sqlite"
    with pytest.raises(ValueError, match="outside"):
        recreate_database(outside, confirmed=True)
    monkeypatch.setattr(safety_module, "DATABASE_DIR", tmp_path)
    with pytest.raises(ValueError, match="Explicit"):
        recreate_database(database)
    assert recreate_database(database, confirmed=True, dry_run=True) is None
    recreated_backup = recreate_database(database, confirmed=True)
    assert recreated_backup is not None and recreated_backup.exists()
    with get_connection(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM clips").fetchone()[0] == 0
    assert audio.read_bytes() == b"must remain"


def test_split_validator_detects_singer_and_performance_leakage(database: Path) -> None:
    add_clip(database, "one", "same-singer", "same-performance")
    add_clip(database, "two", "same-singer", "same-performance")
    with get_connection(database) as connection:
        connection.execute("UPDATE clips SET dataset_split = 'train' WHERE clip_id = 'one'")
        connection.execute("UPDATE clips SET dataset_split = 'test' WHERE clip_id = 'two'")
    leakage = find_split_leakage(database)
    assert "same-singer" in leakage["singers"]
    assert "same-performance" in leakage["performances"]


def test_calibration_repeat_queue_is_reproducible_and_shuffled(database: Path) -> None:
    for index in range(4):
        add_clip(database, f"clip-{index}", f"singer-{index}", f"performance-{index}")
    original = [f"clip-{index}" for index in range(4)]
    batch = create_calibration_batch("baseline", original, db_path=database, seed=8)
    assert calibration_queue(batch, "first", database) == original
    repeated = calibration_queue(batch, "repeat", database)
    assert sorted(repeated) == sorted(original)
    assert repeated != original
