"""Run from shared with python -m database.backup PATH_TO_NEW_BACKUP."""
import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

from database.paths import DB_PATH


def backup_database(destination):
    """SQLite online backup includes committed WAL pages; never replace a file."""
    target = Path(destination).resolve()
    if any(Path(str(target) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
        raise FileExistsError(target)
    with closing(sqlite3.connect(DB_PATH.as_uri() + "?mode=ro", uri=True)) as source:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.touch(mode=0o600, exist_ok=False)
        with closing(sqlite3.connect(target)) as copy:
            source.backup(copy)
            if copy.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise RuntimeError("備份完整性檢查失敗")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="備份目前設定的訓練資料庫")
    parser.add_argument("destination", type=Path)
    print(backup_database(parser.parse_args().destination))
