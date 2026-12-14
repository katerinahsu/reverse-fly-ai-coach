
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth
from database.user_auth import register_user, authenticate_user
from database import workout_repository as repo


with tempfile.TemporaryDirectory() as temp_dir:
    test_db = Path(temp_dir) / "test_workout.db"

    init_database(test_db)
    migrate_user_auth(test_db)

    # 建立兩位不同的使用者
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

    # 使用者登入驗證
    assert authenticate_user(
        "student_a",
        "PasswordForStudentA123!",
        test_db
    ) == user_a

    assert authenticate_user(
        "student_b",
        "PasswordForStudentB123!",
        test_db
    ) == user_b

    # 暫時將 Repository 指向測試資料庫
    with patch.object(repo, "DB_PATH", test_db):

        # A 的訓練紀錄
        repo.save_workout(
            user_id=user_a,
            started_at="2026-12-01T10:00:00",
            completed_sets=2,
            total_reps=20,
            duration_seconds=300,
            error_count=2
        )

        # B 的訓練紀錄
        repo.save_workout(
            user_id=user_b,
            started_at="2026-12-02T10:00:00",
            completed_sets=3,
            total_reps=30,
            duration_seconds=450,
            error_count=5
        )

        # 分別查詢兩個帳號
        history_a = repo.get_workout_history(user_a)
        history_b = repo.get_workout_history(user_b)

    print("===== 個人訓練紀錄隔離測試 =====")
    print("使用者 A：", history_a)
    print("使用者 B：", history_b)

    assert len(history_a) == 1
    assert len(history_b) == 1

    assert history_a[0]["total_reps"] == 20
    assert history_b[0]["total_reps"] == 30

    assert (
        history_a[0]["session_id"]
        != history_b[0]["session_id"]
    )

    print("✅ 不同帳號的訓練紀錄已正確區分！")
