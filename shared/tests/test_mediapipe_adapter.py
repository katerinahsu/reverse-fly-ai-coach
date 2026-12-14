
from types import SimpleNamespace

from analysis.mediapipe_adapter import get_arm_angles


def point(x=0.0, y=0.0, visibility=1.0):
    """模擬 MediaPipe 的人體關鍵點。"""
    return SimpleNamespace(
        x=x,
        y=y,
        visibility=visibility
    )


# 建立 33 個模擬關鍵點
landmarks = [point() for _ in range(33)]

# 左手：完全伸直（180 度）
landmarks[11] = point(0.0, 0.0)
landmarks[13] = point(1.0, 0.0)
landmarks[15] = point(2.0, 0.0)

# 右手：彎曲成直角（90 度）
landmarks[12] = point(0.0, 1.0)
landmarks[14] = point(0.0, 0.0)
landmarks[16] = point(1.0, 0.0)

# 測試一：正常計算
result = get_arm_angles(landmarks)

print("===== MediaPipe 關鍵點轉換測試 =====")
print("左手肘角度：", result["left_elbow_angle"])
print("右手肘角度：", result["right_elbow_angle"])

assert result["left_elbow_angle"] == 180.0
assert result["right_elbow_angle"] == 90.0

# 測試二：左手腕被遮擋
landmarks[15].visibility = 0.2

result = get_arm_angles(landmarks)

print("===== 關鍵點遮擋測試 =====")
print("左手肘角度：", result["left_elbow_angle"])
print("右手肘角度：", result["right_elbow_angle"])

assert result["left_elbow_angle"] is None
assert result["right_elbow_angle"] == 90.0

print("✅ MediaPipe 關鍵點轉換測試全部通過！")
