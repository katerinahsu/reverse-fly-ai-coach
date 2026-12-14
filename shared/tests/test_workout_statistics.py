
from database.workout_statistics import get_workout_statistics

# 指定測試使用者
user_id = "test_user_001"

# 取得統計結果
stats = get_workout_statistics(user_id)

print("===== 俯身飛鳥訓練統計 =====")
print("使用者：", user_id)
print("累計訓練次數：", stats["total_sessions"])
print("累計完成組數：", stats["total_sets"])
print("累計動作次數：", stats["total_reps"])
print("累計訓練秒數：", round(stats["total_duration"], 2))
print("累計錯誤次數：", stats["total_errors"])
print("平均每次訓練秒數：", round(stats["average_duration"], 2))
