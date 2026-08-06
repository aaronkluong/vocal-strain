import argparse
from pathlib import Path

from pipeline.validate import build_report, format_report, write_json_report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Validate dataset readiness and split leakage.")
    parser.add_argument("--json", type=Path, help="Optional JSON report path.")
    args = parser.parse_args()
    report = build_report()
    print(format_report(report))
    if args.json:
        write_json_report(report, args.json)
        print(f"JSON report: {args.json}")
