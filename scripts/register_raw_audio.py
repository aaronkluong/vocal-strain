from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.register import register_raw_audio

if __name__ == "__main__":
    count = register_raw_audio()
    print(f"Registered {count} new raw audio file(s).")
