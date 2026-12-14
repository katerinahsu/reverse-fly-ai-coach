
from database.workout_repository import get_workout_history

# 查詢之前建立的測試帳號
user_id = "test_user_001"

history = get_workout_history(user_id)

print(f"使用者：{user_id}")
print(f"總訓練紀錄：{len(history)} 筆")

for workout in history:
    print("\n--------------------")
    print("紀錄 ID：", workout["session_id"])
    print("訓練日期：", workout["started_at"])
    print("完成組數：", workout["completed_sets"])
    print("總次數：", workout["total_reps"])
    print("訓練秒數：", workout["duration_seconds"])
    print("錯誤次數：", workout["error_count"])
