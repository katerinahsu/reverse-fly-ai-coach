
from analysis.rep_evaluator import RepEvaluator

evaluator = RepEvaluator(
    min_consecutive_frames=3,
    min_valid_ratio=0.7
)

# 第一次動作：有效且無錯誤
for _ in range(8):
    evaluator.update(True, None)

for _ in range(2):
    evaluator.update(False)

result1 = evaluator.finish_rep()

# 第二次動作：有效且連續出錯
for _ in range(10):
    evaluator.update(True, "elbow_too_bent")

result2 = evaluator.finish_rep()

# 第三次動作：有效影格不足
for _ in range(4):
    evaluator.update(True, None)

for _ in range(6):
    evaluator.update(False)

result3 = evaluator.finish_rep()

print("===== 三種動作判定整合測試 =====")
print("第 1 次：", result1)
print("第 2 次：", result2)
print("第 3 次：", result3)

assert result1["status"] == "correct"
assert result2["status"] == "incorrect"
assert result3["status"] == "unreadable"

print("✅ 正確、錯誤、無法判讀三種狀態測試通過！")
