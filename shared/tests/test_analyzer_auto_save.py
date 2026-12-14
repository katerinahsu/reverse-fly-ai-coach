
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from backend.analyzer_manager import AnalyzerManager
from database import workout_repository as repo
from database.init_db import init_database


def make_landmarks():
    return [
        SimpleNamespace(
            x=0.5,
            y=0.5,
            visibility=0.99
        )
        for _ in range(33)
    ]


def test_analyzer_auto_save():
    with tempfile.TemporaryDirectory() as temp_dir:
        test_db = Path(temp_dir) / "test_workout.db"

        init_database(test_db)

        # 建立測試使用者
        user_id = "test_auto_save_user"

        with closing(sqlite3.connect(test_db)) as conn:
            with conn:
                conn.execute(
                    "INSERT INTO users (user_id) VALUES (?)",
                    (user_id,)
                )

        manager = AnalyzerManager()
        session_id = None

        with patch.object(repo, "DB_PATH", test_db):
            session_id = repo.save_workout(
                user_id=user_id,
                started_at="2026-12-10T10:00:00",
                completed_sets=1,
                total_reps=1,
                duration_seconds=60,
                error_count=0
            )

            manager.start(user_id, session_id)

            analyzer = manager._analyzers[
                (user_id, session_id)
            ]

            fake_result = {
                "side": "left",
                "progress": 0.0,
                "count": 1,
                "completed_rep": True,
                "tracking_interrupted": False,
                "rep_result": {
                    "rep_number": 1,
                    "status": "incorrect",
                    "errors": ["elbow_too_bent"],
                    "valid_ratio": 1.0
                }
            }

            # 模擬分析器完成一次動作
            with patch.object(
                analyzer,
                "update",
                return_value=fake_result
            ):
                result = manager.update_and_save(
                    user_id,
                    session_id,
                    make_landmarks()
                )

            assert isinstance(
                result["saved_rep_id"], int
            )
            assert result["count"] == 1

        # 確認完成動作確實寫入 SQLite
        with closing(sqlite3.connect(test_db)) as conn:
            rows = conn.execute("""
                SELECT rep_number, status
                FROM exercise_reps
                WHERE session_id = ?
            """, (session_id,)).fetchall()

        assert rows == [(1, "incorrect")]


def test_database_failure_restores_analyzer():
    manager = AnalyzerManager()

    user_id = "test_user"
    session_id = 99

    manager.start(user_id, session_id)

    analyzer = manager._analyzers[
        (user_id, session_id)
    ]

    # 模擬原本計數為 3
    analyzer.counter.counter.count = 3

    def fake_update(landmarks):
        analyzer.counter.counter.count = 4

        return {
            "side": "left",
            "progress": 0.0,
            "count": 4,
            "completed_rep": True,
            "tracking_interrupted": False,
            "rep_result": {
                "rep_number": 4,
                "status": "correct",
                "errors": [],
                "valid_ratio": 1.0
            }
        }

    # 模擬資料庫寫入失敗
    with (
        patch.object(
            analyzer,
            "update",
            side_effect=fake_update
        ),
        patch(
            "backend.analyzer_manager.save_completed_rep",
            side_effect=sqlite3.OperationalError(
                "模擬資料庫寫入失敗"
            )
        )
    ):
        with pytest.raises(sqlite3.OperationalError):
            manager.update_and_save(
                user_id,
                session_id,
                make_landmarks()
            )

    # 確認計數恢復為 3
    restored = manager._analyzers[
        (user_id, session_id)
    ]

    assert restored.counter.counter.count == 3
