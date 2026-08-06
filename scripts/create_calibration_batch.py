import argparse

from pipeline.calibration import create_calibration_batch


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create first/repeat calibration queues.")
    parser.add_argument("name")
    parser.add_argument("clip_ids", nargs="+")
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()
    print(create_calibration_batch(args.name, args.clip_ids, seed=args.seed))
