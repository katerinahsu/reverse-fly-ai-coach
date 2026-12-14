
from analysis.arm_error_filter import ArmErrorFilter


def make_results(left_angle, left_status,
                 right_angle, right_status):
    return {
        "left": {
            "angle": left_angle,
            "status": left_status
        },
        "right": {
            "angle": right_angle,
            "status": right_status
        }
    }


tracker = ArmErrorFilter(min_consecutive_frames=3)

print("===== 左右手錯誤過濾測試 =====")

# 左手連續 3 個影格彎曲過多，右手正常
for i in range(3):
    tracker.update(
        make_results(120, "incorrect", 160, "correct")
    )

    print(
        f"影格 {i + 1}：",
        tracker.get_confirmed_errors()
    )

assert tracker.get_confirmed_errors() == [
    "left_elbow_too_bent"
]

# 右手再連續出現 3 個影格過度伸直
for i in range(3):
    tracker.update(
        make_results(160, "correct", 178, "incorrect")
    )

assert tracker.get_confirmed_errors() == [
    "left_elbow_too_bent",
    "right_elbow_too_straight"
]

print("左右手累積錯誤：", tracker.get_confirmed_errors())

# 開始新的一次動作，清除先前的錯誤
tracker.reset()

assert tracker.get_confirmed_errors() == []

print("✅ 左右手錯誤過濾測試全部通過！")
