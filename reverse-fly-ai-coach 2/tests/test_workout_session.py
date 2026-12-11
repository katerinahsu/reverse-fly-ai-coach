
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analysis.workout_session import WorkoutSession


# 先用每組 2 下、共 2 組測試
session = WorkoutSession(
    target_sets=2,
    reps_per_set=2
)

session.start()
assert session.state == "running"

# 第一組
session.add_rep()
session.add_rep()

assert session.current_reps == 2
assert session.completed_sets == 1
assert session.state == "paused"

print("第一組完成！")

# 第二組
assert session.next_set()
assert session.current_set == 2
assert session.current_reps == 0

session.add_rep()
session.add_rep()

assert session.completed_sets == 2
assert session.state == "finished"

print("第二組完成！")
print("完成組數：", session.completed_sets)
print("訓練時間：", round(session.elapsed_time(), 2), "秒")

print("組數與計時測試通過！")
