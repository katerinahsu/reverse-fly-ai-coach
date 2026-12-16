"""Exercise inserts only on pytest's isolated database."""
from contextlib import closing
import sqlite3

from database import workout_repository as repo


def test_insert_workout(tmp_path, monkeypatch):
    from database.init_db import init_database

    path = tmp_path / "workout.db"
    init_database(path)
    monkeypatch.setattr(repo, "DB_PATH", path)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("INSERT INTO users(user_id) VALUES ('test_user_001')")
    sid = repo.save_workout("test_user_001", "2026-12-09 13:30:00", 3, 36, 420., 5)
    with closing(sqlite3.connect(path)) as db:
        row = db.execute(
            "SELECT completed_sets,total_reps,duration_seconds,error_count "
            "FROM workout_sessions WHERE session_id=?", (sid,)
        ).fetchone()
        assert row == (3, 36, 420., 5)
