import argparse

from pipeline.paths import DB_PATH, LEGACY_DB_PATH
from pipeline.safety import migrate_legacy_database


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Safely migrate the legacy database to v2.")
    parser.add_argument(
        "--apply", action="store_true", help="Write the new v2 database. Default is dry-run."
    )
    args = parser.parse_args()
    print(f"Legacy database: {LEGACY_DB_PATH.resolve()}")
    print(f"New database: {DB_PATH.resolve()}")
    result = migrate_legacy_database(apply=args.apply)
    print(result)
    print("Migration applied." if args.apply else "Dry run only. Re-run with --apply to migrate.")
