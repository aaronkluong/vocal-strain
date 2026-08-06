import argparse

from pipeline.safety import archive_legacy_files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Copy legacy clips/database into data/archive_v1.")
    parser.add_argument("--confirm-archive", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    operations = archive_legacy_files(confirmed=args.confirm_archive, dry_run=args.dry_run)
    for source, destination in operations:
        print(f"COPY {source.resolve()} -> {destination.resolve()}")
    print("Original files remain in place.")
