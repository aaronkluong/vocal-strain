import argparse

from pipeline.clips import create_clips


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Preview or create clips from an ingested recording."
    )
    parser.add_argument("parent_clip_id")
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--end", type=float)
    parser.add_argument("--clip-length", type=float, default=10)
    parser.add_argument("--overlap", type=float, default=0)
    parser.add_argument("--minimum-mean-volume-db", type=float, default=-55)
    parser.add_argument("--trim-silence", action="store_true")
    parser.add_argument("--silence-threshold-db", type=float, default=-45)
    parser.add_argument("--minimum-silence-duration", type=float, default=0.2)
    parser.add_argument(
        "--write", action="store_true", help="Write proposed clips; default is preview only."
    )
    args = parser.parse_args()
    plans = create_clips(
        args.parent_clip_id,
        start_sec=args.start,
        end_sec=args.end,
        clip_length=args.clip_length,
        overlap=args.overlap,
        minimum_mean_volume_db=args.minimum_mean_volume_db,
        trim_silence=args.trim_silence,
        silence_threshold_db=args.silence_threshold_db,
        minimum_silence_duration=args.minimum_silence_duration,
        dry_run=not args.write,
    )
    for plan in plans:
        print(
            f"{plan.clip_id} {plan.start_sec:.2f}-{plan.end_sec:.2f}s {plan.mean_volume_db:.1f}dB {'WRITE' if plan.write else 'SKIP'} {plan.reason}"
        )
    if not args.write:
        print("Preview only. Re-run with --write to generate files.")
