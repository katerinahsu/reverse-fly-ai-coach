
from types import SimpleNamespace

from analysis.side_view_progress import (
    calculate_side_progress
)


def point(x=0.0, y=0.0, visibility=1.0):
    return SimpleNamespace(
        x=x,
        y=y,
        visibility=visibility
    )


landmarks = [point() for _ in range(33)]

# 左側：清晰可見
landmarks[11] = point(0.0, 0.0, 0.95)
landmarks[13] = point(1.0, 0.0, 0.92)
landmarks[23] = point(0.0, 1.0, 0.94)

# 右側：手肘被遮擋
landmarks[12] = point(0.0, 0.0, 0.90)
landmarks[14] = point(1.0, 0.0, 0.30)
landmarks[24] = point(0.0, 1.0, 0.88)

result = calculate_side_progress(landmarks)

print("===== 側面拍攝動作進度測試 =====")
print("分析側：", result["side"])
print("肩部抬舉角度：", result["angle"])
print("動作進度：", result["progress"])

assert result["side"] == "left"
assert result["angle"] == 90.0
assert result["progress"] == 1.0

# 測試雙側都無法辨識
landmarks[13].visibility = 0.2

result = calculate_side_progress(landmarks)

assert result["side"] is None
assert result["progress"] is None

print("✅ 側面拍攝動作進度測試全部通過！")
