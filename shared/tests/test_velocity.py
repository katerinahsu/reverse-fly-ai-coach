
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analysis.velocity import calculate_velocity


# 測試 1：角度增加
v1 = calculate_velocity(150, 160, 0.0, 0.5)

# 測試 2：角度減少
v2 = calculate_velocity(170, 150, 1.0, 2.0)

# 測試 3：時間差為零
v3 = calculate_velocity(150, 160, 1.0, 1.0)

# 測試 4：無效角度
v4 = calculate_velocity(None, 160, 0.0, 0.5)

print("測試 1｜角度增加：", v1)
print("測試 2｜角度減少：", v2)
print("測試 3｜時間差為零：", v3)
print("測試 4｜無效角度：", v4)

assert abs(v1 - 20) < 0.001
assert abs(v2 - (-20)) < 0.001
assert v3 is None
assert v4 is None

print("全部角速度測試通過！")
