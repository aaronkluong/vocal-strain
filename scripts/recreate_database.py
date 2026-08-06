import argparse

from pipeline.paths import DB_PATH
from pipeline.safety import recreate_database


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Recreate the v2 development database. Never touches audio."
    )
    parser.add_argument("--confirm-delete-database", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-backup", action="store_true")
    args = parser.parse_args()
    print(f"Exact database path: {DB_PATH.resolve()}")
    print("This deletes database records only. It never deletes audio files.")
    backup = recreate_database(
        confirmed=args.confirm_delete_database,
        dry_run=args.dry_run,
        create_backup=not args.no_backup,
    )
    print(
        "Dry run complete; no files changed."
        if args.dry_run
        else f"Database recreated. Backup: {backup}"
    )
