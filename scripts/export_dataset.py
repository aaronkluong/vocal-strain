import argparse

from pipeline.export import export_calibration_ratings, export_dataset


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export canonical dataset manifests.")
    parser.add_argument("--format", choices=("csv", "jsonl"), default="csv")
    parser.add_argument(
        "--category",
        choices=(
            "all",
            "reviewed",
            "training-eligible",
            "rejected",
            "missing-metadata",
            "conflicts",
            "calibration-ratings",
        ),
        default="all",
    )
    args = parser.parse_args()
    if args.category == "calibration-ratings":
        print(export_calibration_ratings(args.format))
    else:
        print(export_dataset(args.format, args.category))
