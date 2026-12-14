
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from database.init_db import init_database
from database import workout_repository as repo
from analysis.side_view_workout_analyzer import SideViewWorkoutAnalyzer


def point(x=0.0, y=0.0, visibility=1.0):
    return SimpleNamespace(
        x=x, y=y, visibility=visibility
    )


def make_landmarks(position, bent=False):
    import math

    landmarks = [point() for _ in range(33)]

    landmarks[11] = point(0, 0, 0.95)
    landmarks[23] = point(0, 1, 0.95)

    # 另一側關鍵點不可辨識
    for index in (12, 14, 16, 24):
        landmarks[index] = point(0, 0, 0.2)

    elbow = (0, 0.5) if position == "down" else (1, 0)
    landmarks[13] = point(*elbow, 0.95)

    angle = 120 if bent else 160
    direction = math.atan2(-elbow[1], -elbow[0])
    wrist_direction = direction + math.radians(angle)

    landmarks[15] = point(
        elbow[0] + math.cos(wrist_direction),
        elbow[1] + math.sin(wrist_direction),
        0.95
    )

    return landmarks


with tempfile.TemporaryDirectory() as temp_dir:
    test_db = Path(temp_dir) / "test_workout.db"
    init_database(test_db)

    with patch.object(repo, "DB_PATH", test_db):
        with closing(sqlite3.connect(test_db)) as conn:
            conn.execute("PRAGMA foreign_keys = ON")

            with conn:
                conn.execute(
                    "INSERT INTO users (user_id) VALUES (?)",
                    ("test_user",)
                )

                cursor = conn.execute("""
                    INSERT INTO workout_sessions (
                        user_id, started_at, completed_sets,
                        total_reps, duration_seconds, error_count
                    ) VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    "test_user",
                    datetime.now().isoformat(timespec="seconds"),
                    1, 2, 60.0, 0
                ))

                session_id = cursor.lastrowid

        analyzer = SideViewWorkoutAnalyzer()

        sequence = [
            ("down", False),
            ("up", False),
            ("up", False),
            ("down", False),
            ("down", True),
            ("up", True),
            ("up", True),
            ("down", True),
        ]

        for position, bent in sequence:
            result = analyzer.update(
                make_landmarks(position, bent)
            )

            if result["completed_rep"]:
                rep = result["rep_result"]

                repo.save_rep_result(
                    session_id=session_id,
                    rep_number=rep["rep_number"],
                    errors=rep["errors"],
                    status=rep["status"]
                )

        with closing(sqlite3.connect(test_db)) as conn:
            saved_reps = conn.execute("""
                SELECT rep_number, status
                FROM exercise_reps
                WHERE session_id = ?
                ORDER BY rep_number
            """, (session_id,)).fetchall()

            saved_errors = conn.execute("""
                SELECT error_type
                FROM exercise_errors
                WHERE session_id = ?
            """, (session_id,)).fetchall()

        print("===== 側面動作與 SQLite 整合測試 =====")
        print("儲存的動作：", saved_reps)
        print("儲存的錯誤：", saved_errors)

        assert saved_reps == [
            (1, "correct"),
            (2, "incorrect")
        ]

        assert saved_errors == [
            ("elbow_too_bent",)
        ]

print("✅ 側面動作結果已成功儲存至 SQLite！")
