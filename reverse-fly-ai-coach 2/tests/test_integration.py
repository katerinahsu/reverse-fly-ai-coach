
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analysis.rep_counter import RepCounter
from analysis.workout_session import WorkoutSession


counter = RepCounter()

# 測試 2 組，每組 2 下
session = WorkoutSession(
    target_sets=2,
    reps_per_set=2
)

session.start()

# 每 5 個數值代表一次完整動作
one_rep = [0.1, 0.4, 0.9, 0.5, 0.1]


def run_one_rep():
    previous_count = counter.count

    for progress in one_rep:
        current_count = counter.update(progress)

        # 只有當次數增加，才通知訓練管理模組
        if current_count > previous_count:
            session.add_rep()

        previous_count = current_count


# 第一組
run_one_rep()
run_one_rep()

assert session.completed_sets == 1
assert session.current_reps == 2
assert session.state == "paused"

print("第一組完成：", session.current_reps, "下")

# 開始第二組
assert session.next_set()

# 第二組
run_one_rep()
run_one_rep()

assert session.completed_sets == 2
assert session.state == "finished"

print("第二組完成：", session.current_reps, "下")
print("總完成次數：", counter.count)

assert counter.count == 4

print("計數與訓練管理整合測試通過！")
