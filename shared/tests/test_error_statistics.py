
from database.workout_repository import get_error_statistics

session_id = 3

statistics = get_error_statistics(session_id)

print(f"===== 第 {session_id} 筆訓練的錯誤統計 =====")

total_errors = 0

for item in statistics:
    print(
        f"錯誤類型：{item['error_type']}，"
        f"次數：{item['error_count']}"
    )

    total_errors += item["error_count"]

print("詳細錯誤紀錄總數：", total_errors)
