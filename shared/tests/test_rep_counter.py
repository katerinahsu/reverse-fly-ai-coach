
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analysis.rep_counter import RepCounter

counter = RepCounter()

# 模擬兩次完整的飛鳥動作
progress_values = [
    0.1, 0.4, 0.9, 0.5, 0.1,
    0.2, 0.6, 0.95, 0.5, 0.1
]

for progress in progress_values:
    count = counter.update(progress)

    print(
        f"進度：{progress} | "
        f"狀態：{counter.state} | "
        f"完成次數：{count}"
    )

assert counter.count == 2

print("自動計數測試通過！")
