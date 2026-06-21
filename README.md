# Vocal Strain Dataset Pipeline

A local-first dataset creation tool for building a labeled vocal-quality dataset from songs or raw audio.

The repo supports:

- ingesting source audio files
- optional vocal isolation using Demucs
- clip generation with ffmpeg
- expert review in a browser UI
- labels for strain, nasality, pitch instability, and breath support
- separation-quality scoring
- SQLite-backed review storage
- CSV/JSONL dataset export

> This is a research/data tooling repo. Only use audio you have the rights or permission to process.

## Tech stack

- Python 3.11+
- FastAPI backend
- SQLite database
- React + Vite reviewer UI
- ffmpeg for audio conversion/clipping
- optional external Demucs command for vocal isolation
- uv for Python env management
- pnpm for frontend packages

## Repo layout

```text
vocal-strain-dataset-pipeline/
├── apps/
│   ├── api/              # FastAPI backend
│   └── reviewer/         # React review UI
├── pipeline/             # ingest, isolate, clip, export logic
├── data/
│   ├── raw/              # put original source audio here
│   ├── isolated/         # isolated vocals land here
│   ├── clips/            # generated review clips land here
│   ├── reviews/          # SQLite db lives here
│   └── exports/          # CSV / JSONL exports
├── scripts/              # command-line utilities
├── docs/                 # operating guides
└── tests/
```

## Install

From the repo root:

```bash
uv sync
pnpm install
```

If `uv sync` complains because the lockfile is missing, run:

```bash
uv lock
uv sync
```

## Start the backend

```bash
uv run uvicorn apps.api.app.main:app --reload --host 0.0.0.0 --port 8000
```

Open API docs:

```text
http://localhost:8000/docs
```

## Start the reviewer UI

In a second terminal:

```bash
cd apps/reviewer
pnpm dev
```

Open:

```text
http://localhost:5173
```


## v0.3 notes

This version intentionally removes `librosa`, `numba`, `llvmlite`, `torch`, and default Demucs installs from the base environment. The reviewer app only needs FastAPI, SQLite, ffmpeg, and React. This avoids build failures on Intel Macs.

For quick testing, use:

```bash
uv sync
pnpm install
uv run python scripts/doctor.py
uv run python scripts/register_raw_audio.py
uv run python scripts/make_clips.py --clip-seconds 8 --hop-seconds 60 --max-clips-per-track 20
pnpm dev:api
```

Then in a second terminal:

```bash
pnpm dev:reviewer
```

## Basic workflow

### 1. Add audio

Place source audio files in:

```text
data/raw/
```

Supported by ffmpeg: `.wav`, `.mp3`, `.m4a`, `.flac`, `.aac`, etc.

### 2. Register raw tracks

```bash
uv run python scripts/register_raw_audio.py
```

This creates track records in the local SQLite database.

### 3. Optional: isolate vocals

Demucs is not installed by default because the PyTorch stack can be painful on Intel Macs. For v1, use raw audio or pre-isolated vocals. Later, install Demucs in a separate compatible environment, make sure the `demucs` command is available on PATH, then run:

```bash
uv run python scripts/isolate_vocals.py
```

If you already have isolated vocal stems, place them in `data/isolated/` and register them manually through the API later.

### 4. Generate clips

```bash
uv run python scripts/make_clips.py --clip-seconds 8 --hop-seconds 60 --max-clips-per-track 20
```

This slices audio into reviewable clips and writes records to the database.

### 5. Review clips

Start backend and frontend, then review clips in the browser.

The expert scores:

- strain
- nasality
- pitch instability
- breath support
- projection
- vocal focus
- separation quality
- usability
- notes/comments

### 6. Export dataset

```bash
uv run python scripts/export_dataset.py --format csv
uv run python scripts/export_dataset.py --format jsonl
```

Exports appear in:

```text
data/exports/
```

## Label scale

Default score scale is 0–4.

```text
0 = none / absent / unusable
1 = weak / barely present
2 = moderate / noticeable
3 = strong / clear
4 = extreme / very clear
```

For `breath_support`, higher means stronger/better support by default. If you want the opposite, edit `pipeline/config/label_schema.json`.

## GitHub upload flow

Create an empty GitHub repo, then from this folder:

```bash
git init
git add .
git commit -m "Initial vocal strain dataset pipeline"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/vocal-strain-dataset-pipeline.git
git push -u origin main
```

Then pull into VS Code elsewhere:

```bash
git clone https://github.com/YOUR_USERNAME/vocal-strain-dataset-pipeline.git
cd vocal-strain-dataset-pipeline
code .
```

## Notes

- `data/raw`, `data/isolated`, `data/clips`, and `data/exports` are gitignored except for `.gitkeep` files.
- Do not commit copyrighted audio files.
- For real experiments, keep a separate private storage bucket or external drive for audio assets.
