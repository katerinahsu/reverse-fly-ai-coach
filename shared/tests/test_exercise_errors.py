
import sqlite3
from contextlib import closing
from datetime import datetime

from database.workout_repository import save_exercise_error
from database.workout_repository import DB_PATH

# 使用剛剛已經完成的第 3 筆模擬訓練
session_id = 3

# 儲存一筆模擬錯誤
error_id = save_exercise_error(
    session_id=session_id,
    occurred_at=datetime.now().isoformat(timespec="seconds"),
    error_type="elbow_too_bent",
    description="手肘彎曲過多"
)

print("✅ 動作錯誤儲存成功！")
print("錯誤紀錄 ID：", error_id)

# 讀取資料，確認內容
with closing(sqlite3.connect(DB_PATH)) as conn, conn:
    result = conn.execute("""
        SELECT
            session_id,
            error_type,
            description
        FROM exercise_errors
        WHERE error_id = ?
    """, (error_id,)).fetchone()

print("錯誤資料：", result)
