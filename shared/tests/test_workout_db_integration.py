
from datetime import datetime

from analysis.workout_session import WorkoutSession
from database.workout_repository import save_workout

# 1. 建立一場模擬訓練
session = WorkoutSession(
    target_sets=2,
    reps_per_set=2
)

# 2. 開始訓練
session.start()

# 3. 模擬完成第一組
session.add_rep()
session.add_rep()

# 4. 進入第二組
session.next_set()

# 5. 模擬完成第二組
session.add_rep()
session.add_rep()

# 6. 取得訓練結果
completed_sets = session.completed_sets
total_reps = 4
duration_seconds = session.elapsed_time()
error_count = 0

# 7. 儲存到資料庫
session_id = save_workout(
    user_id="test_user_001",
    started_at=datetime.now().isoformat(timespec="seconds"),
    completed_sets=completed_sets,
    total_reps=total_reps,
    duration_seconds=duration_seconds,
    error_count=error_count
)

print("訓練狀態：", session.state)
print("完成組數：", completed_sets)
print("總次數：", total_reps)
print("訓練秒數：", round(duration_seconds, 2))
print("資料庫紀錄 ID：", session_id)
