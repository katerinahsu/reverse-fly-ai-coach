
import sqlite3
from contextlib import closing
from datetime import datetime

from database.workout_repository import (
    DB_PATH,
    save_workout,
    save_rep_result
)

# 新增一場模擬訓練
session_id = save_workout(
    user_id="test_user_001",
    started_at=datetime.now().isoformat(timespec="seconds"),
    completed_sets=1,
    total_reps=2,
    duration_seconds=60.0,
    error_count=0
)

# 第一次動作：一種錯誤
save_rep_result(
    session_id=session_id,
    rep_number=1,
    errors=["elbow_too_bent"]
)

# 第二次動作：兩種錯誤
save_rep_result(
    session_id=session_id,
    rep_number=2,
    errors=["elbow_too_bent", "elbow_too_straight"]
)

# 查詢每筆錯誤對應的動作編號
with closing(sqlite3.connect(DB_PATH)) as conn, conn:
    results = conn.execute("""
        SELECT
            r.rep_number,
            e.error_type
        FROM exercise_errors AS e
        JOIN exercise_reps AS r
            ON e.rep_id = r.rep_id
        WHERE e.session_id = ?
        ORDER BY r.rep_number, e.error_type
    """, (session_id,)).fetchall()

print("===== 動作與錯誤關聯測試 =====")
print("訓練 ID：", session_id)

for rep_number, error_type in results:
    print(f"第 {rep_number} 次動作：{error_type}")

assert results == [
    (1, "elbow_too_bent"),
    (2, "elbow_too_bent"),
    (2, "elbow_too_straight")
]

print("✅ 每筆錯誤都成功對應到正確的動作！")

