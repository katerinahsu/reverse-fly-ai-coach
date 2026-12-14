
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.rep_result_saver import save_completed_rep
from database import workout_repository as repo
from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth
from database.user_auth import register_user


def test_save_completed_rep():
    with tempfile.TemporaryDirectory() as temp_dir:
        test_db = Path(temp_dir) / "test_workout.db"

        # 建立暫存資料庫
        init_database(test_db)
        migrate_user_auth(test_db)

        user_id = register_user(
            "student_a",
            "PasswordForStudentA123!",
            test_db
        )

        with patch.object(repo, "DB_PATH", test_db):

            session_id = repo.save_workout(
                user_id=user_id,
                started_at="2026-12-10T10:00:00",
                completed_sets=1,
                total_reps=3,
                duration_seconds=60,
                error_count=0
            )

            # 1. 動作未完成，不應寫入
            result = save_completed_rep(
                user_id,
                session_id,
                {
                    "completed_rep": False,
                    "rep_result": None
                }
            )
            assert result is None

            # 2. 儲存正確動作
            save_completed_rep(
                user_id,
                session_id,
                {
                    "completed_rep": True,
                    "rep_result": {
                        "rep_number": 1,
                        "status": "correct",
                        "errors": [],
                        "valid_ratio": 1.0
                    }
                }
            )

            # 3. 儲存錯誤動作
            save_completed_rep(
                user_id,
                session_id,
                {
                    "completed_rep": True,
                    "rep_result": {
                        "rep_number": 2,
                        "status": "incorrect",
                        "errors": ["elbow_too_bent"],
                        "valid_ratio": 0.95
                    }
                }
            )

            # 4. 儲存無法判讀的動作
            save_completed_rep(
                user_id,
                session_id,
                {
                    "completed_rep": True,
                    "rep_result": {
                        "rep_number": 3,
                        "status": "unreadable",
                        "errors": [],
                        "valid_ratio": 0.4
                    }
                }
            )

            # 5. 動作完成但沒有結果，應拒絕
            with pytest.raises(ValueError):
                save_completed_rep(
                    user_id,
                    session_id,
                    {
                        "completed_rep": True,
                        "rep_result": None
                    }
                )

        # 6. 檢查資料庫實際儲存內容
        with closing(sqlite3.connect(test_db)) as conn:
            reps = conn.execute("""
                SELECT rep_number, status
                FROM exercise_reps
                WHERE session_id = ?
                ORDER BY rep_number
            """, (session_id,)).fetchall()

            errors = conn.execute("""
                SELECT error_type
                FROM exercise_errors
                WHERE session_id = ?
            """, (session_id,)).fetchall()

            error_count = conn.execute("""
                SELECT error_count
                FROM workout_sessions
                WHERE session_id = ?
            """, (session_id,)).fetchone()[0]

        assert reps == [
            (1, "correct"),
            (2, "incorrect"),
            (3, "unreadable")
        ]

        assert errors == [("elbow_too_bent",)]
        assert error_count == 1

        print("✅ 未完成動作不會儲存")
        print("✅ 正確動作儲存成功")
        print("✅ 錯誤動作及錯誤類型儲存成功")
        print("✅ 無法判讀動作儲存成功")
        print("✅ 缺少評估結果時會拒絕寫入")
        print("✅ 資料庫內容及錯誤事件數正確")
