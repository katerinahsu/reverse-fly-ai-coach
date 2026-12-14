
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth
from database.user_auth import register_user, authenticate_user


with tempfile.TemporaryDirectory() as temp_dir:
    test_db = Path(temp_dir) / "test_workout.db"

    init_database(test_db)
    migrate_user_auth(test_db)

    username = "student001"
    password = "TestPassword123!"

    # 1. 註冊帳號
    user_id = register_user(username, password, test_db)
    assert user_id
    print("✅ 使用者註冊成功！")

    # 2. 正確密碼登入
    logged_in_id = authenticate_user(
        username, password, test_db
    )
    assert logged_in_id == user_id
    print("✅ 正確密碼登入成功！")

    # 3. 錯誤密碼不可登入
    assert authenticate_user(
        username, "WrongPassword123!", test_db
    ) is None
    print("✅ 錯誤密碼已拒絕！")

    # 4. 重複帳號不可註冊
    try:
        register_user(username, password, test_db)
    except ValueError:
        print("✅ 重複帳號已拒絕！")
    else:
        raise AssertionError("重複帳號竟然註冊成功")

    # 5. 確認資料庫沒有儲存明文密碼
    with closing(sqlite3.connect(test_db)) as conn:
        stored_hash = conn.execute("""
            SELECT password_hash
            FROM users
            WHERE user_id = ?
        """, (user_id,)).fetchone()[0]

    assert stored_hash != password
    assert stored_hash.startswith("pbkdf2_sha256$")
    print("✅ 密碼沒有以明文儲存！")

print("🎉 使用者帳號註冊與登入測試全部通過！")
