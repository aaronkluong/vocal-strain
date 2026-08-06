import argparse
from pathlib import Path

from pipeline.ingest import ingest_paths


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Safely ingest audio and create 16 kHz mono PCM WAV copies."
    )
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--source-type", default="other")
    parser.add_argument("--singer-id")
    parser.add_argument("--performance-id")
    parser.add_argument("--consent-status", default="unknown")
    parser.add_argument("--commercial-use-allowed", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    for result in ingest_paths(
        args.paths,
        source_type=args.source_type,
        singer_id=args.singer_id,
        performance_id=args.performance_id,
        consent_status=args.consent_status,
        commercial_use_allowed=args.commercial_use_allowed,
        dry_run=args.dry_run,
    ):
        print(f"{result.status.upper():9} {result.source} -> {result.clip_id}: {result.message}")
