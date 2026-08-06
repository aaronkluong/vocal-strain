# Vocal Dataset Pipeline

A local-first system for safely ingesting, processing, reviewing, validating, and exporting short solo-singing recordings. Experts rate five perceived audio qualities: strain, nasality, breath support, perceived projection, and vocal focus. Ratings are descriptive, not medical diagnoses.

## Architecture

- `pipeline/`: SQLite schema, safe audio ingestion, clip planning, splits, exports, validation, calibration, and safety helpers.
- `apps/api/`: FastAPI service with reviewer-scoped review progress.
- `apps/reviewer/`: React/Vite review interface.
- `scripts/`: explicit command-line entry points.
- `tests/`: schema, workflow, safety, split, export, and validation tests.
- `docs/`: annotation, versioning, operations, and collection guidance.

## Setup and start

Requires Python 3.11, ffmpeg/ffprobe, Node 20+, uv, and pnpm.

```bash
uv sync --all-extras
pnpm install
uv run python -m scripts.doctor
uv run python -m scripts.create_database
```

Start the API and reviewer in separate terminals:

```bash
pnpm dev:api
pnpm dev:reviewer
```

Open `http://localhost:5173`. The UI preserves reviewer-specific progress, resumes at the next unreviewed clip, supports prior-review editing, skips, filters, unsaved-change warnings, and keyboard playback/navigation.

## Data layout

```text
data/
├── archive_v1/   # explicit-only copies of legacy assets
├── incoming/     # files awaiting safe ingestion
├── originals/    # immutable copies made during ingestion
├── processed/    # generated 16 kHz mono PCM WAV files
├── rejected/     # reserved for explicitly managed rejected assets
├── manifests/    # generated CSV/JSONL exports and reports
└── databases/    # generated v2 SQLite database and backups
```

Legacy `data/raw`, `data/clips`, and `data/reviews` remain in place. No command moves them automatically.

## Ingest audio

Accepted input is WAV, FLAC, MP3, M4A, or AAC. Always preview first:

```bash
uv run python -m scripts.ingest_audio data/incoming --source-type direct_submission --singer-id singer-001 --performance-id performance-001 --consent-status obtained --dry-run
uv run python -m scripts.ingest_audio data/incoming --source-type direct_submission --singer-id singer-001 --performance-id performance-001 --consent-status obtained
```

Ingestion hashes files for idempotency, preserves source format/sample rate metadata, copies originals without changing them, detects silence and likely clipping, and generates a separate 16 kHz mono PCM WAV. It does not apply loudness normalization. If normalization is ever needed for a separate experiment, version it as a new processing pipeline and never replace prior files.

Long recordings are clipped by previewing content-aware proposals before writing:

```bash
uv run python -m scripts.create_clips PARENT_CLIP_ID --clip-length 10 --overlap 0
uv run python -m scripts.create_clips PARENT_CLIP_ID --start 12 --end 42 --clip-length 10 --write
```

## Metadata and rights

The canonical clip record includes pseudonymous singer, performance, song and source IDs; original/processed filenames and paths; timestamps and duration; recording/device/microphone/style/language/accompaniment fields; source URL and attribution; license, consent and commercial-use status; processing/rejection state; split; hashes; and schema/processing timestamps and versions.

Never use a real name as `singer_id`. Never invent a license. Unknown license or consent is not eligible for commercial training. See [the collection checklist](docs/DATA_COLLECTION_CHECKLIST.md).

## Reviewers and annotation

Create the first reviewer:

```bash
uv run python -m scripts.create_reviewer "Reviewer 001" --experience-level expert
```

Each reviewer can have one active review per clip and annotation version. Multiple experts can review the same clip. Ratings are integer 0–4 and confidence is low/medium/high. Unusable reviews require structured reasons. Read [the annotation guide](docs/ANNOTATION_GUIDE.md) before labeling.

Calibration batches provide a normal first pass and a separately shuffled repeat pass whose queue does not reveal earlier ratings:

```bash
uv run python -m scripts.create_calibration_batch baseline CLIP_ID_1 CLIP_ID_2 --seed 2026
```

## Splits, validation, and exports

Generate a reproducible 70/15/15 singer-held-out split. The command refuses existing assignments unless regeneration is explicit:

```bash
uv run python -m scripts.generate_splits --seed 2026
uv run python -m scripts.validate_dataset --json data/manifests/validation-report.json
```

Validation reports counts, distributions, missing metadata, rights problems, duplicates, disagreements, and singer/performance leakage.

Canonical CSV and JSONL categories are `all`, `reviewed`, `training-eligible`, `rejected`, `missing-metadata`, `conflicts`, and `calibration-ratings`:

```bash
uv run python -m scripts.export_dataset --category training-eligible --format jsonl
```

Exports use reviewer IDs rather than reviewer display names and include metadata, labels, flags, rights, split, and versions.

## Database safety and migration

The v2 database defaults to `data/databases/dataset_v2.sqlite`; the legacy database is not opened or changed during normal v2 setup.

```bash
# Preview legacy migration, then explicitly apply to a new destination
uv run python -m scripts.migrate_database
uv run python -m scripts.migrate_database --apply

# Back up v2
uv run python -m scripts.backup_database

# Show legacy archive copies, then explicitly copy them (never moves originals)
uv run python -m scripts.archive_v1 --confirm-archive --dry-run
uv run python -m scripts.archive_v1 --confirm-archive

# Development-only recreation: preview, then explicitly confirm
uv run python -m scripts.recreate_database --confirm-delete-database --dry-run
uv run python -m scripts.recreate_database --confirm-delete-database
```

Recreation prints and validates the exact database path, backs up by default, and never deletes audio. Do not run it against valuable review data.

## Development checks

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
pnpm build:reviewer
```

Next collection steps are to identify public solo-singing sources, verify their actual licenses and attribution terms, record source metadata, and ingest only after rights review. This repository does not download or scrape those sources.
