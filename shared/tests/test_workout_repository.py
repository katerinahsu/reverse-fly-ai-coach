
from database.workout_repository import save_workout

session_id = save_workout(
    user_id="test_user_001",
    started_at="2026-12-09 14:00:00",
    completed_sets=2,
    total_reps=24,
    duration_seconds=300.0,
    error_count=3
)

print("✅ 訓練紀錄儲存成功！")
print("新增紀錄 ID：", session_id)
