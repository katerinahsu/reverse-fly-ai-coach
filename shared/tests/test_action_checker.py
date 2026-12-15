
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analysis.action_checker import check_elbow_angle


test_cases = [
    (134, "incorrect"),
    (135, "correct"),
    (140, "correct"),
    (160, "correct"),
    (178, "incorrect"),
    (None, "unreadable"),
]

for angle, expected in test_cases:
    result = check_elbow_angle(angle)

    print(
        f"角度：{angle}，"
        f"判斷：{result['status']}，"
        f"提示：{result['message']}"
    )

    assert result["status"] == expected

print("全部動作判斷測試通過！")
