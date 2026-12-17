"""No test in this module opens a production file."""
import os
from contextlib import closing
from pathlib import Path
import sqlite3
import sys

import pytest

from database import backup, init_db, migrate_add_user_auth, paths, user_auth
from database import user_progress, workout_repository


def test_imports_share_isolated_database():
    expected = Path(os.environ["DATABASE_PATH"])
    for module in (backup, init_db, migrate_add_user_auth, paths,
                   user_auth, user_progress, workout_repository):
        assert module.DB_PATH == expected


def test_windows_default_does_not_follow_worktree(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_PATH", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(sys, "platform", "win32")
    for name in ("first", "second"):
        checkout = tmp_path / name
        checkout.mkdir()
        monkeypatch.chdir(checkout)
        assert paths.database_path() == tmp_path / "ReverseFlyAI/data/workout.db"


@pytest.mark.parametrize("bad", ["", "workout.db", "data/workout.db"])
def test_reject_ambiguous_path(monkeypatch, bad):
    monkeypatch.setenv("DATABASE_PATH", bad)
    with pytest.raises(ValueError):
        paths.database_path()


def test_nested_path_and_existing_database(tmp_path, monkeypatch):
    target = tmp_path / "new" / "data" / "workout.db"
    monkeypatch.setenv("DATABASE_PATH", str(target))
    assert paths.database_path() == target
    init_db.init_database(target)
    migrate_add_user_auth.migrate_user_auth(target)
    with closing(sqlite3.connect(target)) as conn, conn:
        conn.execute("INSERT INTO users(user_id) VALUES ('existing')")
        conn.execute("INSERT INTO workout_sessions(user_id,started_at) VALUES ('existing','2026-12-17')")
    init_db.init_database(target)
    migrate_add_user_auth.migrate_user_auth(target)
    with closing(sqlite3.connect(target)) as conn:
        assert conn.execute("SELECT user_id FROM workout_sessions").fetchall() == [("existing",)]


def test_online_backup_keeps_wal_and_refuses_overwrite(tmp_path, monkeypatch):
    source = tmp_path / "source.db"
    monkeypatch.setattr(backup, "DB_PATH", source)
    target = tmp_path / "copies" / "snapshot.db"
    with closing(sqlite3.connect(source)) as conn:
        assert conn.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
        conn.execute("CREATE TABLE events (n INTEGER)")
        conn.execute("INSERT INTO events VALUES(1)")
        conn.commit()
        assert Path(str(source) + "-wal").stat().st_size > 0
        assert Path(str(source) + "-shm").is_file()
        backup.backup_database(target)
        conn.execute("INSERT INTO events VALUES(2)")
        conn.commit()
        with pytest.raises(FileExistsError):
            backup.backup_database(target)
    with closing(sqlite3.connect(target)) as saved:
        assert saved.execute("SELECT n FROM events").fetchall() == [(1,)]
