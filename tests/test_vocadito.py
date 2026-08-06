from pathlib import Path

import pipeline.vocadito as vocadito
from pipeline.db import get_connection
from pipeline.vocadito import best_voiced_window, build_pilot_plan


def test_best_voiced_window_prefers_voiced_region() -> None:
    frames = [(index * 0.5, 220.0 if 8 <= index * 0.5 < 20 else 0.0) for index in range(60)]
    start, proportion = best_voiced_window(frames, audio_duration=30, window=12)
    assert start == 8
    assert proportion == 1


def test_vocadito_plan_has_40_clips_and_preserves_singers(tmp_path: Path, monkeypatch) -> None:
    root = tmp_path / "extracted"
    audio = root / "Audio"
    f0 = root / "Annotations" / "F0"
    audio.mkdir(parents=True)
    f0.mkdir(parents=True)
    rows = ["track_id,singer_id,average_pitch,language"]
    for track_id in range(1, 41):
        singer_number = track_id if track_id <= 29 else track_id - 29
        rows.append(f"{track_id},S{singer_number},55,English")
        (audio / f"vocadito_{track_id}.wav").write_bytes(b"test")
        (f0 / f"vocadito_{track_id}_f0.csv").write_text("0,0\n8,220\n20,220\n")
    (audio / "._vocadito_1.wav").write_bytes(b"ignored")
    hidden = audio / "__MACOSX"
    hidden.mkdir()
    (hidden / "vocadito_99.wav").write_bytes(b"ignored")
    (root / "vocadito_metadata.csv").write_text("\n".join(rows) + "\n")
    monkeypatch.setattr(
        vocadito,
        "probe_audio",
        lambda path: {"duration": 20.0 if path.stem == "vocadito_1" else 10.0},
    )

    plans, failures = build_pilot_plan(root, tmp_path / "processed")

    assert failures == []
    assert len(plans) == 40
    assert len({plan.singer_id for plan in plans}) == 29
    assert plans[0].clip_id == "vocadito_track_1_pilot"
    assert plans[0].duration_sec == 12
    assert plans[1].duration_sec == 10
    assert plans[0].singer_id == plans[29].singer_id == "vocadito_S1"


def test_write_pilot_creates_standard_outputs_manifest_and_rows(
    tmp_path: Path, monkeypatch
) -> None:
    dataset_root = tmp_path / "extracted"
    output_dir = tmp_path / "processed"
    database = tmp_path / "dataset.sqlite"
    manifest = tmp_path / "vocadito_pilot.csv"
    audio = dataset_root / "Audio"
    f0 = dataset_root / "Annotations" / "F0"
    audio.mkdir(parents=True)
    f0.mkdir(parents=True)
    metadata = ["track_id,singer_id,average_pitch,language"]
    for track_id in range(1, 41):
        singer_number = track_id if track_id <= 29 else track_id - 29
        metadata.append(f"{track_id},S{singer_number},55,English")
        (audio / f"vocadito_{track_id}.wav").write_bytes(f"original-{track_id}".encode())
        (f0 / f"vocadito_{track_id}_f0.csv").write_text("0,220\n10,220\n")
    (dataset_root / "vocadito_metadata.csv").write_text("\n".join(metadata) + "\n")
    monkeypatch.setattr(
        vocadito, "probe_audio", lambda path: {"duration": 10.0, "sample_rate": 44100}
    )
    monkeypatch.setattr(
        vocadito,
        "create_processed_wav",
        lambda source, output, **kwargs: (
            output.parent.mkdir(parents=True, exist_ok=True),
            output.write_bytes(output.name.encode()),
        ),
    )
    plans, failures = build_pilot_plan(dataset_root, output_dir)

    vocadito.write_pilot(plans, db_path=database, manifest_path=manifest)

    assert failures == []
    assert len(list(output_dir.glob("*.wav"))) == 40
    assert len(manifest.read_text().splitlines()) == 41
    with get_connection(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM clips").fetchone()[0] == 40
        row = connection.execute(
            "SELECT source_track_id, average_pitch, consent_status FROM clips WHERE clip_id = ?",
            ("vocadito_track_1_pilot",),
        ).fetchone()
        assert tuple(row) == ("1", 55.0, "public_dataset_license")
