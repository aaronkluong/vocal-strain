from __future__ import annotations

import shutil
import sys

from pipeline.paths import DATABASE_DIR, INCOMING_DIR, MANIFEST_DIR, ORIGINALS_DIR, PROCESSED_DIR


def main() -> int:
    print("Vocal Dataset Pipeline Doctor")
    print(f"Python: {sys.version.split()[0]}")
    missing = False
    for name in ("ffmpeg", "ffprobe"):
        location = shutil.which(name)
        print(f"{name}: {location or 'MISSING'}")
        missing = missing or location is None
    for path in (INCOMING_DIR, ORIGINALS_DIR, PROCESSED_DIR, MANIFEST_DIR, DATABASE_DIR):
        print(f"directory: {path.resolve()} {'OK' if path.exists() else 'MISSING'}")
    return int(missing)


if __name__ == "__main__":
    raise SystemExit(main())
