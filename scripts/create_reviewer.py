import argparse

from pipeline.db import get_connection, init_db


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create a dataset reviewer.")
    parser.add_argument("display_name")
    parser.add_argument("--experience-level")
    args = parser.parse_args()
    init_db()
    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO reviewers(display_name, experience_level) VALUES (?, ?)",
            (args.display_name, args.experience_level),
        )
    print(f"Created reviewer {cursor.lastrowid}: {args.display_name}")
