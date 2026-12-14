
import sys
from pathlib import Path

# 讓 Python 找得到 analysis 資料夾
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analysis.angles import calculate_angle


# 測試 1：手臂完全伸直
angle1 = calculate_angle(
    (0, 0),
    (1, 0),
    (2, 0)
)

print("測試 1｜手臂伸直：", angle1)

# 測試 2：手肘彎曲 90 度
angle2 = calculate_angle(
    (0, 0),
    (1, 0),
    (1, 1)
)

print("測試 2｜手肘彎曲：", angle2)

# 測試 3：座標重疊
angle3 = calculate_angle(
    (1, 0),
    (1, 0),
    (2, 0)
)

print("測試 3｜無效座標：", angle3)


# 自動檢查結果
assert abs(angle1 - 180) < 0.001
assert abs(angle2 - 90) < 0.001
assert angle3 is None

print("全部測試通過！")
