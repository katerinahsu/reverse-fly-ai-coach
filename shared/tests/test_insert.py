
import sqlite3
from pathlib import Path

# 找到資料庫位置
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "database" / "workout.db"

if not DB_PATH.is_file():
    raise FileNotFoundError(f"找不到資料庫：{DB_PATH}")

with sqlite3.connect(DB_PATH) as conn:

    # 啟用外鍵檢查
    conn.execute("PRAGMA foreign_keys = ON")

    # 1. 建立模擬使用者
    conn.execute("""
        INSERT OR IGNORE INTO users (user_id)
        VALUES (?)
    """, ("test_user_001",))

    # 2. 新增一筆訓練紀錄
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
        "test_user_001",
        "2026-12-09 13:30:00",
        3,
        36,
        420.0,
        5
    ))

    # 取得新增紀錄的 ID
    session_id = cursor.lastrowid

    conn.commit()

    # 3. 讀取剛剛新增的紀錄
    result = conn.execute("""
        SELECT
            session_id,
            user_id,
            started_at,
            completed_sets,
            total_reps,
            duration_seconds,
            error_count
        FROM workout_sessions
        WHERE session_id = ?
    """, (session_id,)).fetchone()

print("新增訓練紀錄成功！")
print("訓練資料：", result)
