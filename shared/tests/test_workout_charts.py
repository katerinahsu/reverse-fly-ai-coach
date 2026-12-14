
from database.workout_charts import (
    plot_reps_trend,
    plot_errors_trend,
    plot_duration_trend
)

user_id = "test_user_001"

# 產生三張趨勢圖
reps_path = plot_reps_trend(user_id)
errors_path = plot_errors_trend(user_id)
duration_path = plot_duration_trend(user_id)

# 確認三張 PNG 都有建立
for path in [reps_path, errors_path, duration_path]:
    if path is not None and path.is_file():
        print("✅ 圖表確認存在：", path.name)
    else:
        print("❌ 圖表建立失敗")
