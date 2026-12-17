"""Isolate the legacy report examples from local workout history."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("SESSION_SECRET", "pytest-local-only")

# Override even an inherited production path before importing any database code.
_tmp = TemporaryDirectory()
_test_db = Path(_tmp.name).resolve() / "test.db"
os.environ["DATABASE_PATH"] = str(_test_db)

from database import workout_repository as repo
from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth
import pytest

if repo.DB_PATH != _test_db:
    raise RuntimeError("測試中止：資料庫模組已載入其他路徑")
init_database(repo.DB_PATH)
migrate_user_auth(repo.DB_PATH)


@pytest.fixture
def mixed_session():
    sid = repo.save_workout("test_user_001", "2026-01-01T12:00:00", 1, 3, 20, 0)
    repo.save_rep_result(sid, 1, [])
    repo.save_rep_result(sid, 2, ["elbow_too_bent"])
    repo.save_rep_result(sid, 3, [], "unreadable")
    return sid


# Older example scripts read sessions 1–4 during test collection.
import sqlite3
from contextlib import closing

with closing(sqlite3.connect(repo.DB_PATH)) as conn:
    with conn:
        conn.execute("INSERT INTO users(user_id) VALUES ('test_user_001')")
for i in range(4):
    session = repo.save_workout("test_user_001", f"2026-01-0{i+1}", 1, 3, 30, 0)
repo.save_rep_result(session, 1, [])
repo.save_rep_result(session, 2, ["elbow_too_bent"])
repo.save_rep_result(session, 3, ["elbow_too_bent"])

# Report examples use session 6 with one and two errors respectively.
for i in (5, 6):
    session = repo.save_workout("test_user_001", f"2026-01-0{i}", 1, 2, 20, 0)
repo.save_rep_result(session, 1, ["elbow_too_bent"])
repo.save_rep_result(session, 2, ["elbow_too_bent", "arm_not_high_enough"])
