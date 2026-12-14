
from analysis.arm_analyzer import evaluate_overall_posture


def make_results(left, right):
    return {
        "left": {"status": left},
        "right": {"status": right}
    }


test_cases = [
    ("correct", "correct", "correct"),
    ("correct", "incorrect", "incorrect"),
    ("incorrect", "incorrect", "incorrect"),
    ("correct", "unreadable", "unreadable"),
    ("incorrect", "unreadable", "unreadable"),
]

print("===== 左右手整體姿勢判定測試 =====")

for left, right, expected in test_cases:
    result = evaluate_overall_posture(
        make_results(left, right)
    )

    print(
        f"左手：{left} / 右手：{right}"
        f" → 整體：{result['status']}"
    )

    assert result["status"] == expected

print("✅ 五種整體姿勢判定情境全部通過！")
