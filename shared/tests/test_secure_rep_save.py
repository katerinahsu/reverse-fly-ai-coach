
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import pytest

from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth
from database.user_auth import register_user
from database import workout_repository as repo


def test_secure_rep_save():
    with tempfile.TemporaryDirectory() as temp_dir:
        test_db = Path(temp_dir) / "test_workout.db"

        # 建立獨立測試資料庫
        init_database(test_db)
        migrate_user_auth(test_db)

        user_a = register_user(
            "student_a",
            "PasswordForStudentA123!",
            test_db
        )

        user_b = register_user(
            "student_b",
            "PasswordForStudentB123!",
            test_db
        )

        # 暫時將 Repository 指向測試資料庫
        with patch.object(repo, "DB_PATH", test_db):

            session_id = repo.save_workout(
                user_id=user_a,
                started_at="2026-12-10T10:00:00",
                completed_sets=1,
                total_reps=2,
                duration_seconds=60,
                error_count=0
            )

            # A 可以儲存自己的動作
            rep_id = repo.save_rep_result_for_user(
                user_id=user_a,
                session_id=session_id,
                rep_number=1,
                errors=["elbow_too_bent"],
                status="incorrect"
            )

            assert isinstance(rep_id, int)

            # B 不可以修改 A 的訓練紀錄
            with pytest.raises(LookupError):
                repo.save_rep_result_for_user(
                    user_id=user_b,
                    session_id=session_id,
                    rep_number=2,
                    errors=[],
                    status="correct"
                )

            # 相同動作編號不可重複儲存
            with pytest.raises(sqlite3.IntegrityError):
                repo.save_rep_result_for_user(
                    user_id=user_a,
                    session_id=session_id,
                    rep_number=1,
                    errors=[],
                    status="correct"
                )

        # 確認失敗的寫入沒有留下資料
        with closing(sqlite3.connect(test_db)) as conn:
            reps = conn.execute("""
                SELECT rep_number, status
                FROM exercise_reps
                WHERE session_id = ?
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

        assert reps == [(1, "incorrect")]
        assert errors == [("elbow_too_bent",)]
        assert error_count == 1

        print("✅ 擁有者可以儲存動作")
        print("✅ 其他使用者無法修改紀錄")
        print("✅ 重複動作編號已拒絕")
        print("✅ 失敗交易未留下多餘資料")


