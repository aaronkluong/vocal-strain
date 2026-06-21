from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from pipeline.db import get_connection, init_db
from pipeline.paths import ISOLATED_DIR


def has_demucs() -> bool:
    return shutil.which("demucs") is not None


def isolate_with_demucs(two_stems: str = "vocals") -> int:
    """Run Demucs on registered raw tracks and attach the resulting vocal stem if found.

    This intentionally stays simple for v1. Demucs output folder structure can vary by model;
    the code searches for a vocals.wav file under data/isolated/demucs_out.
    """
    if not has_demucs():
        raise RuntimeError("Demucs is not installed. Install Demucs in a separate environment, then make sure the demucs command is available on PATH")

    init_db()
    output_root = ISOLATED_DIR / "demucs_out"
    output_root.mkdir(parents=True, exist_ok=True)
    updated = 0

    with get_connection() as con:
        tracks = con.execute("SELECT * FROM tracks ORDER BY id").fetchall()
        for track in tracks:
            source_path = Path(track["source_path"])
            if not source_path.exists():
                continue
            subprocess.run(
                ["demucs", "--two-stems", two_stems, "-o", str(output_root), str(source_path)],
                check=True,
            )
            matches = list(output_root.rglob("vocals.wav"))
            if not matches:
                continue
            latest = max(matches, key=lambda p: p.stat().st_mtime)
            dest = ISOLATED_DIR / f"track_{track['id']:05d}_vocals.wav"
            shutil.copy2(latest, dest)
            con.execute("UPDATE tracks SET isolated_path = ? WHERE id = ?", (str(dest), track["id"]))
            updated += 1
    return updated
