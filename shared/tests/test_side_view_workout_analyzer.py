
import math
from types import SimpleNamespace

from analysis.side_view_workout_analyzer import SideViewWorkoutAnalyzer


def point(x=0.0, y=0.0, visibility=1.0):
    return SimpleNamespace(
        x=x,
        y=y,
        visibility=visibility
    )


def make_landmarks(position, bent=False):
    landmarks = [point() for _ in range(33)]

    # 左側為主要分析側
    landmarks[11] = point(0.0, 0.0, 0.95)
    landmarks[23] = point(0.0, 1.0, 0.95)

    # 右側不可辨識
    landmarks[12] = point(0.0, 0.0, 0.2)
    landmarks[14] = point(0.0, 0.0, 0.2)
    landmarks[16] = point(0.0, 0.0, 0.2)
    landmarks[24] = point(0.0, 1.0, 0.2)

    if position == "down":
        elbow = (0.0, 0.5)
    elif position == "up":
        elbow = (1.0, 0.0)
    else:
        raise ValueError("不支援的位置")

    landmarks[13] = point(*elbow, 0.95)

    # 產生指定的手肘角度
    target_angle = 120 if bent else 160

    upper_direction = math.atan2(
        -elbow[1],
        -elbow[0]
    )

    wrist_direction = (
        upper_direction + math.radians(target_angle)
    )

    wrist = (
        elbow[0] + math.cos(wrist_direction),
        elbow[1] + math.sin(wrist_direction)
    )

    landmarks[15] = point(*wrist, 0.95)

    return landmarks


analyzer = SideViewWorkoutAnalyzer()

print("===== 側面完整動作整合測試 =====")

# 第一次動作：正常
sequence1 = [
    make_landmarks("down"),
    make_landmarks("up"),
    make_landmarks("up"),
    make_landmarks("down"),
]

for landmarks in sequence1:
    result = analyzer.update(landmarks)

print("第 1 次：", result["rep_result"])

assert result["count"] == 1
assert result["rep_result"]["status"] == "correct"

# 第二次動作：連續出現彎曲過多
sequence2 = [
    make_landmarks("down", bent=True),
    make_landmarks("up", bent=True),
    make_landmarks("up", bent=True),
    make_landmarks("down", bent=True),
]

for landmarks in sequence2:
    result = analyzer.update(landmarks)

print("第 2 次：", result["rep_result"])

assert result["count"] == 2
assert result["rep_result"]["status"] == "incorrect"
assert "elbow_too_bent" in result["rep_result"]["errors"]

print("✅ 側面自動計次與動作品質整合測試通過！")
