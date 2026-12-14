
from database.workout_charts import plot_error_rate_trend

user_id = "test_user_001"

output_path = plot_error_rate_trend(user_id)

if output_path is not None and output_path.is_file():
    print("✅ 錯誤率趨勢圖 PNG 已建立！")
else:
    print("❌ 圖表建立失敗")
