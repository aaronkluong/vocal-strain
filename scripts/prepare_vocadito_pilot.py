import argparse
from collections import Counter
from pathlib import Path

from pipeline.vocadito import build_pilot_plan, original_hashes, write_pilot


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Prepare the 40-clip Vocadito reviewer pilot.")
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument(
        "--apply", action="store_true", help="Create processed audio, database rows, and manifest."
    )
    args = parser.parse_args()
    plans, failures = build_pilot_plan(args.dataset_root)
    before = original_hashes(plans)
    for plan in plans:
        print(
            f"track={plan.track_id:02d} singer={plan.singer_id:<12} "
            f"window={plan.start_sec:.3f}-{plan.end_sec:.3f}s "
            f"duration={plan.duration_sec:.3f}s voiced={plan.voiced_proportion:.3%}"
        )
    print(f"Proposed clips: {len(plans)}")
    print(f"Unique singers: {len({plan.singer_id for plan in plans})}")
    distribution = Counter(round(plan.duration_sec, 1) for plan in plans)
    print(f"Duration distribution: {dict(sorted(distribution.items()))}")
    print(f"Validation failures: {failures or 'none'}")
    if original_hashes(plans) != before:
        failures.append("original hashes changed during planning")
    if failures:
        raise SystemExit("Validation failed; no files were written.")
    if args.apply:
        write_pilot(plans)
        print("Processed clips, database rows, and manifest created.")
    else:
        print("Dry run successful; no files were written. Re-run with --apply after approval.")
