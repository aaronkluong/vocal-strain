from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path


def run_command(command: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(command, check=True, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise RuntimeError(
            f"Missing command: {command[0]}. Install it and ensure it is on PATH."
        ) from exc
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.strip() or exc.stdout.strip()
        raise RuntimeError(f"Command failed: {' '.join(command)}\n{detail}") from exc


def probe_audio(input_path: Path) -> dict[str, float | int | str]:
    result = run_command(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=sample_rate,channels,codec_name:format=duration,format_name",
            "-of",
            "json",
            str(input_path),
        ]
    )
    payload = json.loads(result.stdout)
    if not payload.get("streams"):
        raise ValueError(f"No audio stream found: {input_path}")
    stream = payload["streams"][0]
    return {
        "duration": float(payload["format"]["duration"]),
        "sample_rate": int(stream["sample_rate"]),
        "channels": int(stream["channels"]),
        "codec": stream["codec_name"],
        "format": payload["format"]["format_name"],
    }


def measure_audio_levels(
    input_path: Path, start: float | None = None, duration: float | None = None
) -> dict[str, float]:
    command = ["ffmpeg", "-hide_banner"]
    if start is not None:
        command.extend(["-ss", str(start)])
    command.extend(["-i", str(input_path)])
    if duration is not None:
        command.extend(["-t", str(duration)])
    command.extend(["-af", "volumedetect", "-f", "null", "-"])
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    values: dict[str, float] = {}
    for key in ("mean_volume", "max_volume"):
        match = re.search(rf"{key}:\s*(-?inf|[-\d.]+) dB", result.stderr)
        if match:
            values[key] = -1000.0 if match.group(1) == "-inf" else float(match.group(1))
    return values


def create_processed_wav(
    input_path: Path,
    output_path: Path,
    *,
    start: float | None = None,
    duration: float | None = None,
    trim_silence: bool = False,
    silence_threshold_db: float = -45.0,
    minimum_silence_duration: float = 0.2,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    command = ["ffmpeg", "-hide_banner", "-n"]
    if start is not None:
        command.extend(["-ss", str(start)])
    command.extend(["-i", str(input_path)])
    if duration is not None:
        command.extend(["-t", str(duration)])
    command.extend(["-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le"])
    if trim_silence:
        command.extend(
            [
                "-af",
                f"silenceremove=start_periods=1:start_duration={minimum_silence_duration}:"
                f"start_threshold={silence_threshold_db}dB:stop_periods=1:"
                f"stop_duration={minimum_silence_duration}:stop_threshold={silence_threshold_db}dB",
            ]
        )
    command.append(str(output_path))
    run_command(command)


def ffmpeg_clip(input_path: Path, output_path: Path, start: float, duration: float) -> None:
    create_processed_wav(input_path, output_path, start=start, duration=duration)


def ffprobe_duration_seconds(input_path: Path) -> float:
    return float(probe_audio(input_path)["duration"])
