import argparse

from pipeline.splits import generate_singer_held_out_splits


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Assign reproducible singer-held-out dataset splits."
    )
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--regenerate", action="store_true")
    args = parser.parse_args()
    result = generate_singer_held_out_splits(seed=args.seed, regenerate=args.regenerate)
    print(f"Assigned {len(result['assignments'])} clips with seed {args.seed}.")
    if result["missing_singer_ids"]:
        print(f"WARNING: {len(result['missing_singer_ids'])} clips lack singer IDs.")
