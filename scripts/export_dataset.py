from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import argparse

from pipeline.export import export_dataset


def main() -> None:
    parser = argparse.ArgumentParser(description="Export reviewed clips to CSV or JSONL.")
    parser.add_argument("--format", choices=["csv", "jsonl"], default="csv")
    args = parser.parse_args()
    out = export_dataset(args.format)
    print(f"Exported dataset to {out}")


if __name__ == "__main__":
    main()
