# Operating Guide

## What to upload first

Do not upload a giant music library at the start. For a smoke test, use 2–3 short files.

Best first uploads:

1. one clean vocal stem, 20–60 seconds
2. one full song or performance, 20–60 seconds
3. one intentionally messy clip with reverb, backing vocals, or instrumental bleed

Put files in `data/raw/`.

## Suggested clip length

Start with 6–10 second clips.

Shorter clips are easier to grade but may lose vocal context. Longer clips contain more context but may mix multiple vocal qualities.

Recommended v1 command:

```bash
uv run python scripts/make_clips.py --clip-seconds 8 --hop-seconds 6
```

## Label definitions

All default labels are 0–4.

### Strain

Perceived vocal tension, pressed phonation, harshness, or effort.

### Nasality

How nasal or mask-focused the vocal tone sounds.

### Pitch instability

Wobble, pitch drift, cracking, or uncontrolled intonation.

### Breath support

Steadiness and support of airflow. In this repo, higher means better support.

### Separation quality

How clean the isolated vocal is. Higher means cleaner separation.

## Expert comments

Use comments for anything the model should not infer from the label alone:

- harmony overlaps lead vocal
- clip has too much bleed
- vibrato mistaken for pitch instability
- strain is stylistic, not harmful sounding
- breath support differs between phrases

## Data hygiene

Keep raw copyrighted audio out of GitHub. The repo gitignores the actual audio folders by default.

Commit only code, schemas, sample metadata, and documentation.
