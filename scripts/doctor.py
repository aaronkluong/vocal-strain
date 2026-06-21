from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import shutil
import sys

from pipeline.db import init_db
from pipeline.paths import CLIP_DIR, EXPORT_DIR, ISOLATED_DIR, RAW_DIR


def main() -> int:
    print("Vocal Strain Dataset Pipeline Doctor")
    print("------------------------------------")
    print(f"Python: {sys.version.split()[0]}")
    for name in ["ffmpeg", "ffprobe"]:
        path = shutil.which(name)
        print(f"{name}: {path or 'MISSING'}")
    for path in [RAW_DIR, ISOLATED_DIR, CLIP_DIR, EXPORT_DIR]:
        path.mkdir(parents=True, exist_ok=True)
        print(f"dir: {path} OK")
    init_db()
    print("db: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
