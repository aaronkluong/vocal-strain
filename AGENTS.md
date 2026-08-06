# Repository guidance

This repository collects and annotates short solo-singing recordings for modeling perceived strain, nasality, breath support, projection, and vocal focus. These are the only rating dimensions. Do not introduce an additional intonation-stability rating.

Preserve original audio byte-for-byte. Never delete, rename, move, normalize, or overwrite files in `data/raw`, `data/incoming`, or `data/originals`. Never modify or remove the legacy database automatically. Generated audio belongs only in `data/processed`; generated databases and manifests must remain uncommitted.

Use pseudonymous singer IDs, keep every singer and performance within one dataset split, and validate leakage after split changes. Unknown licenses and consent are not approved for commercial training. Never invent rights metadata or expose reviewer personal names in public exports. Ratings describe perceived qualities in a recording and must not be presented as medical diagnoses.

Before changes, run `git status`, inventory audio/database files, and use a task branch. After changes, run `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `pnpm build:reviewer`, the dataset validator, and a repository-wide search for prohibited rating remnants.

Do not automatically modify `.git`, `.env`, audio files, `data/reviews/vocal_reviews.sqlite`, files under `data/archive_v1`, or generated files under `data/databases` and `data/manifests`. Database recreation and legacy archiving require explicit confirmation commands and must never be run speculatively.
