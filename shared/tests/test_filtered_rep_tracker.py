
from analysis.filtered_rep_tracker import FilteredRepTracker
from analysis.error_rate import calculate_error_rate

tracker = FilteredRepTracker(min_consecutive_frames=3)

# 第一次動作：只有一個短暫錯誤影格
tracker.update("elbow_too_bent")
tracker.update(None)
result1 = tracker.finish_rep()

# 第二次動作：連續三個影格出現錯誤
for _ in range(3):
    tracker.update("elbow_too_bent")
result2 = tracker.finish_rep()

# 第三次動作：正常
for _ in range(5):
    tracker.update(None)
result3 = tracker.finish_rep()

# 第四次動作：兩種不同錯誤都達到門檻
for _ in range(3):
    tracker.update("elbow_too_bent")

for _ in range(3):
    tracker.update("elbow_too_straight")

result4 = tracker.finish_rep()

print("===== 防誤判整合測試 =====")

for result in [result1, result2, result3, result4]:
    print(result)

error_rate = calculate_error_rate(
    tracker.total_reps,
    tracker.incorrect_reps
)

print("總動作次數：", tracker.total_reps)
print("錯誤動作次數：", tracker.incorrect_reps)
print("錯誤率：", error_rate, "%")

assert result1["is_correct"] is True
assert result2["errors"] == ["elbow_too_bent"]
assert result3["is_correct"] is True
assert result4["errors"] == [
    "elbow_too_bent",
    "elbow_too_straight"
]
assert error_rate == 50.0

print("✅ 防誤判與動作追蹤整合測試通過！")
