from __future__ import annotations


def isolate_with_demucs(two_stems: str = "vocals") -> int:
    raise RuntimeError(
        "Automatic stem isolation is not part of dataset v2. Isolate a copy externally, "
        "then ingest that copy with recording_type=isolated_stem. Originals must remain unchanged."
    )
