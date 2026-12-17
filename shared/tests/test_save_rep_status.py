
import sqlite3
from contextlib import closing
from datetime import datetime

from database.workout_repository import (
    DB_PATH,
    save_workout,
    save_rep_result
)

# 建立一場新的模擬訓練
session_id = save_workout(
    user_id="test_user_001",
    started_at=datetime.now().isoformat(timespec="seconds"),
    completed_sets=1,
    total_reps=3,
    duration_seconds=60.0,
    error_count=0
)

# 第一次：正確
save_rep_result(
    session_id, 1, [], status="correct"
)

# 第二次：錯誤
save_rep_result(
    session_id, 2,
    ["elbow_too_bent"],
    status="incorrect"
)

# 第三次：無法判讀
save_rep_result(
    session_id, 3, [], status="unreadable"
)

# 查詢資料庫，確認三種狀態都成功儲存
with closing(sqlite3.connect(DB_PATH)) as conn, conn:
    results = conn.execute("""
        SELECT rep_number, status
        FROM exercise_reps
        WHERE session_id = ?
        ORDER BY rep_number
    """, (session_id,)).fetchall()

print("===== 三種動作狀態儲存測試 =====")
print("訓練 ID：", session_id)

for rep_number, status in results:
    print(f"第 {rep_number} 次：{status}")

assert results == [
    (1, "correct"),
    (2, "incorrect"),
    (3, "unreadable")
]

print("✅ 正確、錯誤、無法判讀三種狀態儲存成功！")
