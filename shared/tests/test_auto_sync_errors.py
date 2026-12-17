
import sqlite3
from contextlib import closing
from datetime import datetime

from database.workout_repository import (
    DB_PATH,
    save_exercise_error
)

session_id = 3

# 新增前先讀取錯誤總數
with closing(sqlite3.connect(DB_PATH)) as conn, conn:
    before = conn.execute("""
        SELECT error_count
        FROM workout_sessions
        WHERE session_id = ?
    """, (session_id,)).fetchone()[0]

# 新增一筆模擬錯誤
error_id = save_exercise_error(
    session_id=session_id,
    occurred_at=datetime.now().isoformat(timespec="seconds"),
    error_type="elbow_too_straight",
    description="手肘過直"
)

# 新增後重新讀取總數與明細筆數
with closing(sqlite3.connect(DB_PATH)) as conn, conn:
    after = conn.execute("""
        SELECT error_count
        FROM workout_sessions
        WHERE session_id = ?
    """, (session_id,)).fetchone()[0]

    detail_count = conn.execute("""
        SELECT COUNT(*)
        FROM exercise_errors
        WHERE session_id = ?
    """, (session_id,)).fetchone()[0]

print("===== 動作錯誤自動同步測試 =====")
print("新增前錯誤總數：", before)
print("新增錯誤 ID：", error_id)
print("新增後錯誤總數：", after)
print("錯誤明細筆數：", detail_count)

assert after == detail_count
assert after == before + 1

print("✅ 新增錯誤後，自動同步成功！")
