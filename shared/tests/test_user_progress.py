
import tempfile
from pathlib import Path
from unittest.mock import patch

from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth
from database.user_auth import register_user
from database.user_progress import get_user_progress
from database import workout_repository as repo


with tempfile.TemporaryDirectory() as temp_dir:
    test_db = Path(temp_dir) / "test_workout.db"

    # 建立獨立測試資料庫
    init_database(test_db)
    migrate_user_auth(test_db)

    # 建立兩個不同帳號
    user_a = register_user(
        "student_a", "PasswordForStudentA123!", test_db
    )
    user_b = register_user(
        "student_b", "PasswordForStudentB123!", test_db
    )

    with patch.object(repo, "DB_PATH", test_db):

        # 使用者 A：第一次訓練
        session_a1 = repo.save_workout(
            user_a, "2026-12-01T10:00:00",
            1, 3, 60.0, 0
        )

        repo.save_rep_result(session_a1, 1, [], "correct")
        repo.save_rep_result(
            session_a1, 2,
            ["elbow_too_bent"], "incorrect"
        )
        repo.save_rep_result(
            session_a1, 3, [], "unreadable"
        )

        # 使用者 A：第二次訓練，全部無法判讀
        session_a2 = repo.save_workout(
            user_a, "2026-12-08T10:00:00",
            1, 2, 60.0, 0
        )

        repo.save_rep_result(
            session_a2, 1, [], "unreadable"
        )
        repo.save_rep_result(
            session_a2, 2, [], "unreadable"
        )

        # 使用者 B：自己的訓練紀錄
        session_b = repo.save_workout(
            user_b, "2026-12-05T10:00:00",
            1, 1, 30.0, 0
        )

        repo.save_rep_result(
            session_b, 1, [], "correct"
        )

    # 分別取得每位使用者的歷史成績
    progress_a = get_user_progress(user_a, test_db)
    progress_b = get_user_progress(user_b, test_db)

    print("===== 個人歷史成績測試 =====")

    for record in progress_a:
        print(
            f"日期：{record['date']} | "
            f"次數：{record['total_reps']} | "
            f"錯誤率：{record['error_rate']} | "
            f"正確率：{record['accuracy']}"
        )

    # A 有兩筆紀錄，B 只有一筆
    assert len(progress_a) == 2
    assert len(progress_b) == 1

    # 確認依日期排序，且沒有混入 B 的紀錄
    assert [
        r["session_id"] for r in progress_a
    ] == [session_a1, session_a2]

    assert progress_b[0]["session_id"] == session_b

    # A 第一次：1 正確、1 錯誤、1 無法判讀
    assert progress_a[0]["error_rate"] == 50.0
    assert progress_a[0]["accuracy"] == 50.0
    assert progress_a[0]["unreadable_reps"] == 1

    # A 第二次：全部無法判讀，不能當作 0% 錯誤
    assert progress_a[1]["error_rate"] is None
    assert progress_a[1]["accuracy"] is None

    # B 的正確率為 100%
    assert progress_b[0]["accuracy"] == 100.0

print("✅ 個人歷史訓練資料測試全部通過！")
