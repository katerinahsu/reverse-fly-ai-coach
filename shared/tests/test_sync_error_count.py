
import sqlite3
from contextlib import closing

from database.workout_repository import (
    DB_PATH,
    sync_error_count
)

session_id = 3

# 同步訓練錯誤總數
total_errors = sync_error_count(session_id)

# 重新查詢訓練總表
with closing(sqlite3.connect(DB_PATH)) as conn, conn:
    result = conn.execute("""
        SELECT error_count
        FROM workout_sessions
        WHERE session_id = ?
    """, (session_id,)).fetchone()

print("===== 錯誤總數同步測試 =====")
print("錯誤明細總數：", total_errors)
print("訓練總表錯誤數：", result[0])

assert total_errors == result[0]

print("✅ 錯誤總數同步成功！")
