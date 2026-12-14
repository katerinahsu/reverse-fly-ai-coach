
from analysis.rep_quality import RepQualityTracker

tracker = RepQualityTracker(min_valid_ratio=0.7)

# 第一次動作：10 個影格中，8 個有效
for _ in range(8):
    tracker.update(True)

for _ in range(2):
    tracker.update(False)

result1 = tracker.finish_rep()

print("第 1 次動作品質：", result1)

assert result1["is_readable"] is True
assert result1["valid_ratio"] == 0.8

# 第二次動作：10 個影格中，只有 4 個有效
for _ in range(4):
    tracker.update(True)

for _ in range(6):
    tracker.update(False)

result2 = tracker.finish_rep()

print("第 2 次動作品質：", result2)

assert result2["is_readable"] is False
assert result2["valid_ratio"] == 0.4

# 第三次：完全沒有資料
result3 = tracker.finish_rep()

assert result3["is_readable"] is False
assert result3["valid_ratio"] == 0.0

print("✅ 單次動作品質判定測試全部通過！")
