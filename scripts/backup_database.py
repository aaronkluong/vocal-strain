from pipeline.paths import DB_PATH
from pipeline.safety import backup_database


if __name__ == "__main__":
    print(f"Backup created: {backup_database(DB_PATH)}")
