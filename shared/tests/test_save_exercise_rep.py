
from datetime import datetime

from analysis.rep_error_tracker import RepErrorTracker
from analysis.error_rate import calculate_error_rate
from database.workout_repository import (
    save_workout,
    save_exercise_rep
)

# 建立新的模擬訓練
session_id = save_workout(
    user_id="test_user_001",
    started_at=datetime.now().isoformat(timespec="seconds"),
    completed_sets=1,
    total_reps=3,
    duration_seconds=60.0,
    error_count=0
)

tracker = RepErrorTracker()

# 第一次動作：錯誤
for _ in range(10):
    tracker.add_frame_error("elbow_too_bent")
result1 = tracker.finish_rep()

# 第二次動作：正確
result2 = tracker.finish_rep()

# 第三次動作：錯誤
tracker.add_frame_error("elbow_too_bent")
tracker.add_frame_error("elbow_too_straight")
result3 = tracker.finish_rep()

# 將三次動作的判定結果儲存到資料庫
for result in [result1, result2, result3]:
    save_exercise_rep(
        session_id=session_id,
        rep_number=result["rep_number"],
        is_correct=result["is_correct"]
    )

error_rate = calculate_error_rate(
    tracker.total_reps,
    tracker.incorrect_reps
)

print("===== 單次動作儲存測試 =====")
print("訓練紀錄 ID：", session_id)
print("總動作次數：", tracker.total_reps)
print("錯誤動作次數：", tracker.incorrect_reps)
print("錯誤率：", error_rate, "%")

assert tracker.total_reps == 3
assert tracker.incorrect_reps == 2
assert error_rate == 66.67

print("✅ 三次動作已寫入資料庫！")
