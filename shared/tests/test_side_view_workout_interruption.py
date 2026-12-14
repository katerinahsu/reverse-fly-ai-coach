"""模擬影格：驗證追蹤中斷不污染下一次完成動作。"""
import math
from types import SimpleNamespace

from analysis.side_view_workout_analyzer import SideViewWorkoutAnalyzer


def point(x=0.0, y=0.0, visibility=1.0):
    return SimpleNamespace(x=x, y=y, visibility=visibility)


def landmarks(position, bent=False):
    pts = [point() for _ in range(33)]
    pts[11] = point(0, 0, 0.95)
    pts[23] = point(0, 1, 0.95)
    for i in (12, 14, 16, 24):
        pts[i] = point(0, 0, 0.2)
    if position == "missing":
        pts[13] = point(0, 0, 0.1)
        pts[15] = point(0, 0, 0.1)
        return pts
    elbow = (0.0, 0.5) if position == "down" else (1.0, 0.0)
    pts[13] = point(*elbow, 0.95)
    desired = math.radians(120 if bent else 160)
    direction = math.atan2(-elbow[1], -elbow[0]) + desired
    pts[15] = point(elbow[0] + math.cos(direction),
                    elbow[1] + math.sin(direction), 0.95)
    return pts


analyzer = SideViewWorkoutAnalyzer()

# 第 1 次正常完成，rep_number=1。
for position in ("down", "up", "up", "down"):
    result = analyzer.update(landmarks(position))
assert result["count"] == 1
assert result["rep_result"]["status"] == "correct"

# 下一次尚未完成就累積 3 個錯誤影格。
for position in ("up", "up", "up"):
    result = analyzer.update(landmarks(position, bent=True))
assert result["count"] == 1

# 遺失 3 個影格 → 取消半次動作及其錯誤。
for _ in range(3):
    result = analyzer.update(landmarks("missing"))
assert result["tracking_interrupted"] is True
assert result["count"] == 1
assert result["rep_result"] is None

# 追蹤恢復後完整完成正常動作，不應繼承舊錯誤。
for position in ("down", "up", "up", "down"):
    result = analyzer.update(landmarks(position))
assert result["count"] == 2
assert result["rep_result"]["rep_number"] == 2
assert result["rep_result"]["status"] == "correct"
assert result["rep_result"]["errors"] == []

print("✅ 中斷後的舊錯誤未污染下一次動作，累積次數正確！")
