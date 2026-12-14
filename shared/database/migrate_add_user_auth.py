
import sqlite3
from contextlib import closing
from pathlib import Path

from database.workout_repository import DB_PATH


def migrate_user_auth(db_path=DB_PATH):
    """為既有 users 資料表增加帳號驗證欄位。"""

    db_path = Path(db_path)

    if not db_path.is_file():
        raise FileNotFoundError(
            f"資料庫不存在：{db_path}"
        )

    with closing(sqlite3.connect(db_path)) as conn:
        columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(users)"
            )
        }

        if "user_id" not in columns:
            raise RuntimeError(
                "users 資料表結構不正確"
            )

        with conn:
            if "username" not in columns:
                conn.execute("""
                    ALTER TABLE users
                    ADD COLUMN username TEXT
                """)

            if "password_hash" not in columns:
                conn.execute("""
                    ALTER TABLE users
                    ADD COLUMN password_hash TEXT
                """)

            if "created_at" not in columns:
                conn.execute("""
                    ALTER TABLE users
                    ADD COLUMN created_at TEXT
                """)

            conn.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                    idx_users_username
                ON users(username)
            """)

    print("✅ 使用者帳號欄位升級成功！")


if __name__ == "__main__":
    migrate_user_auth()
