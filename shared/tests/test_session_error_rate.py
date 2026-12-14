
from database.workout_repository import get_session_error_rate

# 使用剛剛建立的第 4 筆訓練
session_id = 4

result = get_session_error_rate(session_id)

print("===== 資料庫錯誤率查詢 =====")
print("訓練紀錄 ID：", result["session_id"])
print("總動作次數：", result["total_reps"])
print("錯誤動作次數：", result["incorrect_reps"])
print("錯誤率：", result["error_rate"], "%")

assert result["total_reps"] == 3
assert result["incorrect_reps"] == 2
assert result["error_rate"] == 66.67

print("✅ 資料庫錯誤率計算測試通過！")
