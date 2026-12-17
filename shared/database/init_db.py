
import sqlite3
from pathlib import Path
from contextlib import closing

if __package__:
    from .paths import DB_PATH
else:
    from paths import DB_PATH


def init_database(db_path=DB_PATH):
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as conn:
        with conn:
            # 啟用外鍵約束
            conn.execute("PRAGMA foreign_keys = ON")

            # 使用者資料表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY
                )
            """)

            # 訓練紀錄資料表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS workout_sessions (
                    session_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    completed_sets INTEGER NOT NULL DEFAULT 0,
                    total_reps INTEGER NOT NULL DEFAULT 0,
                    duration_seconds REAL NOT NULL DEFAULT 0,
                    error_count INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                )
            """)
            
            # 每一次動作的判定紀錄
            
            conn.execute("""
    CREATE TABLE IF NOT EXISTS exercise_reps (
        rep_id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id INTEGER NOT NULL,
        rep_number INTEGER NOT NULL,
        is_correct INTEGER NOT NULL
            CHECK (is_correct IN (0, 1)),
        status TEXT NOT NULL
            CHECK (
                status IN (
                    'correct',
                    'incorrect',
                    'unreadable'
                )
            ),
        FOREIGN KEY (session_id)
            REFERENCES workout_sessions(session_id),
        UNIQUE (session_id, rep_number)
    )
""")

            # 動作錯誤紀錄資料表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS exercise_errors (
                    error_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    rep_id INTEGER,
                    occurred_at TEXT NOT NULL,
                    error_type TEXT NOT NULL,
                    description TEXT,
                    FOREIGN KEY (session_id)
                        REFERENCES workout_sessions(session_id),
                    FOREIGN KEY (rep_id)
                        REFERENCES exercise_reps(rep_id)
                )
            """)


            conn.commit()

    print("資料庫建立成功！")
    print(f"資料庫位置：{db_path}")


if __name__ == "__main__":
    init_database()
