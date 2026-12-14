
from analysis.error_rate import calculate_error_rate

assert calculate_error_rate(10, 3) == 30.0
assert calculate_error_rate(30, 3) == 10.0
assert calculate_error_rate(10, 0) == 0.0
assert calculate_error_rate(0, 0) == 0.0
assert calculate_error_rate(4, 4) == 100.0

print("✅ 錯誤率計算測試全部通過！")

print("訓練 A：", calculate_error_rate(10, 3), "%")
print("訓練 B：", calculate_error_rate(30, 3), "%")

