
from analysis.rep_error_tracker import RepErrorTracker
from analysis.error_rate import calculate_error_rate

tracker = RepErrorTracker()

# 第一次動作：同一錯誤連續出現多個影格
for _ in range(10):
    tracker.add_frame_error("elbow_too_bent")

result1 = tracker.finish_rep()

# 第二次動作：沒有錯誤
result2 = tracker.finish_rep()

# 第三次動作：出現兩種錯誤
tracker.add_frame_error("elbow_too_bent")
tracker.add_frame_error("elbow_too_straight")
result3 = tracker.finish_rep()

print("第 1 次動作：", result1)
print("第 2 次動作：", result2)
print("第 3 次動作：", result3)

error_rate = calculate_error_rate(
    tracker.total_reps,
    tracker.incorrect_reps
)

print("總動作次數：", tracker.total_reps)
print("錯誤動作次數：", tracker.incorrect_reps)
print("錯誤率：", error_rate, "%")

assert tracker.total_reps == 3
assert tracker.incorrect_reps == 2
assert error_rate == 66.67

print("✅ 單次動作錯誤追蹤測試通過！")
