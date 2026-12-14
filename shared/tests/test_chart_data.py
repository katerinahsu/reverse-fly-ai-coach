
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth
from database.user_auth import register_user
from database.chart_data import get_user_chart_data
from database import workout_repository as repo


with tempfile.TemporaryDirectory() as temp_dir:
    test_db = Path(temp_dir) / "test_workout.db"

    # 建立獨立的測試資料庫
    init_database(test_db)
    migrate_user_auth(test_db)

    # 建立兩位測試使用者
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

    with patch.object(repo, "DB_PATH", test_db):

        # A 的第一次訓練：1 正確、1 錯誤
        session_a1 = repo.save_workout(
            user_a, "2026-12-01T10:00:00",
            1, 2, 60.0, 0
        )
        repo.save_rep_result(session_a1, 1, [], "correct")
        repo.save_rep_result(
            session_a1, 2,
            ["elbow_too_bent"], "incorrect"
        )

        # A 的第二次訓練：全部無法判讀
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

        # B 的訓練：全部正確
        session_b = repo.save_workout(
            user_b, "2026-12-05T10:00:00",
            1, 1, 30.0, 0
        )
        repo.save_rep_result(
            session_b, 1, [], "correct"
        )

    # 取得各自的圖表資料
    chart_a = get_user_chart_data(user_a, test_db)
    chart_b = get_user_chart_data(user_b, test_db)

    print("===== 使用者 A 的圖表資料 =====")
    print(json.dumps(chart_a, ensure_ascii=False, indent=2))

    print("===== 使用者 B 的圖表資料 =====")
    print(json.dumps(chart_b, ensure_ascii=False, indent=2))

    # 確認 A 的兩筆資料
    assert chart_a["labels"] == [
        "2026-12-01", "2026-12-08"
    ]
    assert chart_a["datasets"]["error_rate"] == [
        50.0, None
    ]
    assert chart_a["datasets"]["accuracy"] == [
        50.0, None
    ]
    assert chart_a["datasets"]["total_reps"] == [
        2, 2
    ]

    # 確認 B 不會取得 A 的資料
    assert chart_b["labels"] == ["2026-12-05"]
    assert chart_b["datasets"]["accuracy"] == [100.0]

    # 確認 Python None 能正確轉成 JSON null
    json_text = json.dumps(chart_a)
    assert "null" in json_text

print("✅ 個人折線圖資料測試全部通過！")
