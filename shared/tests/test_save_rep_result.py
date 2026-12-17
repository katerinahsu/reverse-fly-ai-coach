
import sqlite3
from contextlib import closing
from datetime import datetime

from analysis.rep_error_tracker import RepErrorTracker
from database.workout_repository import (
    DB_PATH,
    save_workout,
    save_rep_result,
    get_session_error_rate
)

# 建立一場新模擬訓練
session_id = save_workout(
    user_id="test_user_001",
    started_at=datetime.now().isoformat(timespec="seconds"),
    completed_sets=1,
    total_reps=3,
    duration_seconds=60.0,
    error_count=0
)

tracker = RepErrorTracker()

# 第一次動作：錯誤連續出現
for _ in range(10):
    tracker.add_frame_error("elbow_too_bent")
result1 = tracker.finish_rep()

# 第二次動作：正確
result2 = tracker.finish_rep()

# 第三次動作：兩種錯誤
tracker.add_frame_error("elbow_too_bent")
tracker.add_frame_error("elbow_too_straight")
result3 = tracker.finish_rep()

# 將三次動作與錯誤類型一起儲存
for result in [result1, result2, result3]:
    save_rep_result(
        session_id=session_id,
        rep_number=result["rep_number"],
        errors=result["errors"]
    )

# 查詢資料庫中的錯誤率
rate_result = get_session_error_rate(session_id)

# 查詢錯誤事件總數
with closing(sqlite3.connect(DB_PATH)) as conn, conn:
    error_count = conn.execute("""
        SELECT error_count
        FROM workout_sessions
        WHERE session_id = ?
    """, (session_id,)).fetchone()[0]

print("===== 動作與錯誤整合測試 =====")
print("訓練 ID：", session_id)
print("動作總數：", rate_result["total_reps"])
print("錯誤動作數：", rate_result["incorrect_reps"])
print("錯誤率：", rate_result["error_rate"], "%")
print("錯誤事件數：", error_count)

assert rate_result["total_reps"] == 3
assert rate_result["incorrect_reps"] == 2
assert rate_result["error_rate"] == 66.67
assert error_count == 3

print("✅ 動作判定與錯誤類型整合儲存成功！")
