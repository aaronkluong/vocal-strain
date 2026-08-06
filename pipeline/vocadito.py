from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from pathlib import Path

from pipeline.audio import create_processed_wav, probe_audio
from pipeline.db import get_connection, init_db
from pipeline.ingest import sha256_file
from pipeline.paths import DB_PATH, MANIFEST_DIR, PROCESSED_DIR

SOURCE_NAME = "Vocadito"
SOURCE_URL = "https://doi.org/10.5281/zenodo.5578807"
LICENSE = "CC-BY-4.0"
ATTRIBUTION = (
    "Vocadito dataset by Rachel Bittner, Katherine Pasalo, Juan José Bosch, "
    "Gabriel Meseguer-Brocal, and David Rubinstein, licensed under CC BY 4.0."
)


@dataclass(frozen=True)
class PilotClip:
    track_id: int
    clip_id: str
    original_file: str
    processed_file: str
    singer_id: str
    performance_id: str
    language: str
    average_pitch: float
    start_sec: float
    end_sec: float
    duration_sec: float
    voiced_proportion: float
    source_name: str = SOURCE_NAME
    source_type: str = "public_dataset"
    source_url: str = SOURCE_URL
    license: str = LICENSE
    consent_status: str = "public_dataset_license"
    commercial_use_allowed: bool = True
    attribution_text: str = ATTRIBUTION


def _track_number(path: Path) -> int:
    return int(path.stem.removeprefix("vocadito_"))


def load_f0(path: Path) -> list[tuple[float, float]]:
    with path.open(newline="", encoding="utf-8-sig") as file:
        return [(float(row[0]), float(row[1])) for row in csv.reader(file) if len(row) >= 2]


def best_voiced_window(
    frames: list[tuple[float, float]], audio_duration: float, window: float = 12
) -> tuple[float, float]:
    if audio_duration <= window:
        return 0.0, sum(f0 > 0 for _, f0 in frames) / max(len(frames), 1)
    latest_start = audio_duration - window
    candidates = sorted(
        {0.0, latest_start, *(min(timestamp, latest_start) for timestamp, _ in frames)}
    )
    best_start = 0.0
    best_ratio = -1.0
    left = right = voiced = 0
    for start in candidates:
        while left < len(frames) and frames[left][0] < start:
            if left < right and frames[left][1] > 0:
                voiced -= 1
            left += 1
        right = max(right, left)
        while right < len(frames) and frames[right][0] < start + window:
            if frames[right][1] > 0:
                voiced += 1
            right += 1
        total = right - left
        ratio = voiced / total if total else 0.0
        if ratio > best_ratio:
            best_start, best_ratio = start, ratio
    return best_start, best_ratio


def build_pilot_plan(
    dataset_root: Path, output_dir: Path = PROCESSED_DIR / "vocadito_pilot"
) -> tuple[list[PilotClip], list[str]]:
    audio_dir = dataset_root / "Audio"
    metadata_path = dataset_root / "vocadito_metadata.csv"
    f0_dir = dataset_root / "Annotations" / "F0"
    audio_files = sorted(
        (
            path
            for path in audio_dir.rglob("*.wav")
            if "__MACOSX" not in path.parts and not path.name.startswith("._")
        ),
        key=_track_number,
    )
    with metadata_path.open(newline="", encoding="utf-8-sig") as file:
        metadata = {int(row["track_id"]): row for row in csv.DictReader(file)}
    failures: list[str] = []
    plans: list[PilotClip] = []
    for audio_path in audio_files:
        track_id = _track_number(audio_path)
        row = metadata.get(track_id)
        f0_path = f0_dir / f"vocadito_{track_id}_f0.csv"
        if row is None or not f0_path.is_file():
            failures.append(f"track {track_id}: missing metadata or F0 annotation")
            continue
        duration = float(probe_audio(audio_path)["duration"])
        if duration < 8:
            failures.append(f"track {track_id}: recording is only {duration:.3f}s")
            continue
        frames = load_f0(f0_path)
        if duration <= 15:
            start, end = 0.0, duration
            voiced = sum(f0 > 0 for _, f0 in frames) / max(len(frames), 1)
        else:
            start, voiced = best_voiced_window(frames, duration)
            end = start + 12
        clip_id = f"vocadito_track_{track_id}_pilot"
        plans.append(
            PilotClip(
                track_id=track_id,
                clip_id=clip_id,
                original_file=str(audio_path),
                processed_file=str(output_dir / f"{clip_id}.wav"),
                singer_id=f"vocadito_{row['singer_id']}",
                performance_id=f"vocadito_track_{track_id}",
                language=row["language"],
                average_pitch=float(row["average_pitch"]),
                start_sec=start,
                end_sec=end,
                duration_sec=end - start,
                voiced_proportion=voiced,
            )
        )
    if len(audio_files) != 40:
        failures.append(f"expected 40 audio files, found {len(audio_files)}")
    if len(plans) != 40:
        failures.append(f"expected 40 valid plans, found {len(plans)}")
    singer_count = len({plan.singer_id for plan in plans})
    if singer_count != 29:
        failures.append(f"expected 29 singer IDs, found {singer_count}")
    if any(not 8 <= plan.duration_sec <= 15 for plan in plans):
        failures.append("one or more proposed clips are outside the 8–15 second range")
    return plans, failures


def original_hashes(plans: list[PilotClip]) -> dict[str, str]:
    return {plan.original_file: sha256_file(Path(plan.original_file)) for plan in plans}


def write_pilot(
    plans: list[PilotClip],
    *,
    db_path: Path = DB_PATH,
    manifest_path: Path = MANIFEST_DIR / "vocadito_pilot.csv",
) -> None:
    if len(plans) != 40:
        raise ValueError("Refusing to write anything unless exactly 40 clips validate")
    before = original_hashes(plans)
    for plan in plans:
        output = Path(plan.processed_file)
        if output.exists():
            raise FileExistsError(f"Refusing to overwrite processed clip: {output}")
    for plan in plans:
        create_processed_wav(
            Path(plan.original_file),
            Path(plan.processed_file),
            start=plan.start_sec,
            duration=plan.duration_sec,
        )
        processed_duration = float(probe_audio(Path(plan.processed_file))["duration"])
        if not 8 <= processed_duration <= 15:
            raise ValueError(f"Processed duration failed validation: {plan.clip_id}")
    if original_hashes(plans) != before:
        raise RuntimeError("An original file changed; refusing database and manifest writes")

    init_db(db_path)
    with get_connection(db_path) as connection:
        for plan in plans:
            original_probe = probe_audio(Path(plan.original_file))
            connection.execute(
                """INSERT INTO clips (
                    clip_id, singer_id, performance_id, source_id, source_track_id,
                    source_name, source_type, original_filename, processed_filename,
                    original_path, processed_path, start_sec, end_sec, duration_sec,
                    recording_type, language, accompaniment_type, source_url, license,
                    attribution_text, consent_status, commercial_use_allowed,
                    original_format, original_sample_rate, average_pitch, content_sha256,
                    processing_status
                ) VALUES (?, ?, ?, ?, ?, ?, 'public_dataset', ?, ?, ?, ?, ?, ?, ?,
                    'natural_phrase', ?, 'a_cappella', ?, ?, ?, 'public_dataset_license',
                    1, 'wav', ?, ?, ?, 'processed')""",
                (
                    plan.clip_id,
                    plan.singer_id,
                    plan.performance_id,
                    plan.performance_id,
                    str(plan.track_id),
                    SOURCE_NAME,
                    Path(plan.original_file).name,
                    Path(plan.processed_file).name,
                    plan.original_file,
                    plan.processed_file,
                    plan.start_sec,
                    plan.end_sec,
                    plan.duration_sec,
                    plan.language,
                    SOURCE_URL,
                    LICENSE,
                    ATTRIBUTION,
                    int(original_probe["sample_rate"]),
                    plan.average_pitch,
                    sha256_file(Path(plan.processed_file)),
                ),
            )
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(asdict(plans[0])))
        writer.writeheader()
        writer.writerows(asdict(plan) for plan in plans)
