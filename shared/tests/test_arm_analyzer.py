
from types import SimpleNamespace

from analysis.arm_analyzer import analyze_arms


def point(x=0.0, y=0.0, visibility=1.0):
    return SimpleNamespace(
        x=x,
        y=y,
        visibility=visibility
    )


landmarks = [point() for _ in range(33)]

# 左手：160 度（預期正確）
landmarks[11] = point(0.0, 0.0)
landmarks[13] = point(1.0, 0.0)
landmarks[15] = point(1.94, 0.342)

# 右手：90 度（預期彎曲過多）
landmarks[12] = point(0.0, 1.0)
landmarks[14] = point(0.0, 0.0)
landmarks[16] = point(1.0, 0.0)

result = analyze_arms(landmarks)

print("===== 左右手肘動作分析 =====")

for side in ("left", "right"):
    print(f"{side}：", result[side])

assert result["left"]["status"] == "correct"
assert result["right"]["status"] == "incorrect"

print("✅ 左右手肘動作分析測試通過！")

