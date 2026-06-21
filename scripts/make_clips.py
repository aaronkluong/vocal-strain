from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import argparse

from pipeline.clips import generate_clips


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate review clips from registered tracks.")
    parser.add_argument("--clip-seconds", type=float, default=8.0)
    parser.add_argument("--hop-seconds", type=float, default=6.0)
    parser.add_argument("--raw", action="store_true", help="Use raw audio even when isolated stems exist.")
    parser.add_argument("--max-clips-per-track", type=int, default=None, help="Optional cap for quick UI testing.")
    args = parser.parse_args()

    count = generate_clips(
        clip_seconds=args.clip_seconds,
        hop_seconds=args.hop_seconds,
        prefer_isolated=not args.raw,
        max_clips_per_track=args.max_clips_per_track,
    )
    print(f"Generated {count} new clip record(s).")


if __name__ == "__main__":
    main()
