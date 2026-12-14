
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth


with tempfile.TemporaryDirectory() as temp_dir:
    test_db = Path(temp_dir) / "test_workout.db"

    # 1. 建立全新測試資料庫
    init_database(test_db)

    # 2. 建立一位舊版測試使用者
    with closing(sqlite3.connect(test_db)) as conn:
        with conn:
            conn.execute("""
                INSERT INTO users (user_id)
                VALUES (?)
            """, ("test_user_001",))

    # 3. 第一次執行資料庫升級
    migrate_user_auth(test_db)

    # 4. 第二次執行，確認不會重複新增欄位
    migrate_user_auth(test_db)

    # 5. 檢查資料庫結構與原始使用者
    with closing(sqlite3.connect(test_db)) as conn:
        columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(users)"
            )
        }

        user = conn.execute("""
            SELECT user_id
            FROM users
            WHERE user_id = ?
        """, ("test_user_001",)).fetchone()

        indexes = conn.execute("""
            PRAGMA index_list(users)
        """).fetchall()

    print("===== 使用者帳號資料庫升級測試 =====")
    print("users 欄位：", sorted(columns))
    print("舊使用者：", user)

    assert {
        "user_id",
        "username",
        "password_hash",
        "created_at"
    }.issubset(columns)

    assert user == ("test_user_001",)

    assert any(
        row[1] == "idx_users_username" and row[2] == 1
        for row in indexes
    )

    print("✅ 帳號欄位建立成功！")
    print("✅ 舊使用者資料保留成功！")
    print("✅ 重複執行升級沒有問題！")
    print("✅ 使用者名稱唯一索引建立成功！")
