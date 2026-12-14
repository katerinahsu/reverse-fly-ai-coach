
import sqlite3
import tempfile
from pathlib import Path
from contextlib import closing
from unittest.mock import patch

from database.init_db import init_database
from database import workout_repository as repo


with tempfile.TemporaryDirectory() as temp_dir:

    test_db = Path(temp_dir) / "test_workout.db"

    # 1. 建立全新測試資料庫
    init_database(test_db)

    # 2. 暫時將儲存函式指向測試資料庫
    with patch.object(repo, "DB_PATH", test_db):

        # 建立測試使用者與訓練
        with closing(sqlite3.connect(test_db)) as conn:
            conn.execute("PRAGMA foreign_keys = ON")

            with conn:
                conn.execute("""
                    INSERT INTO users (user_id)
                    VALUES (?)
                """, ("test_user",))

                cursor = conn.execute("""
                    INSERT INTO workout_sessions (
                        user_id,
                        started_at,
                        completed_sets,
                        total_reps,
                        duration_seconds,
                        error_count
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    "test_user",
                    "2026-12-09T15:00:00",
                    1,
                    3,
                    60.0,
                    0
                ))

                session_id = cursor.lastrowid

        # 3. 舊版函式：儲存正確動作
        repo.save_exercise_rep(
            session_id=session_id,
            rep_number=1,
            is_correct=True
        )

        # 4. 新版函式：儲存錯誤動作
        repo.save_rep_result(
            session_id=session_id,
            rep_number=2,
            errors=["elbow_too_bent"],
            status="incorrect"
        )

        # 5. 新版函式：儲存無法判讀動作
        repo.save_rep_result(
            session_id=session_id,
            rep_number=3,
            errors=[],
            status="unreadable"
        )

        # 6. 重新查詢資料庫
        with closing(sqlite3.connect(test_db)) as conn:
            results = conn.execute("""
                SELECT rep_number, status
                FROM exercise_reps
                WHERE session_id = ?
                ORDER BY rep_number
            """, (session_id,)).fetchall()

            error_count = conn.execute("""
                SELECT error_count
                FROM workout_sessions
                WHERE session_id = ?
            """, (session_id,)).fetchone()[0]

        print("===== 新舊儲存函式整合測試 =====")

        for rep_number, status in results:
            print(f"第 {rep_number} 次：{status}")

        print("錯誤事件數：", error_count)

        assert results == [
            (1, "correct"),
            (2, "incorrect"),
            (3, "unreadable")
        ]

        assert error_count == 1

print("✅ 新舊儲存函式在全新資料庫中均可正常寫入！")
