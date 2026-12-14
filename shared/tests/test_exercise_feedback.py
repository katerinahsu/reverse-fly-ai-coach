
from analysis.exercise_feedback import get_error_feedback

# 測試手肘彎曲過多
result1 = get_error_feedback("elbow_too_bent")

print("錯誤名稱：", result1["name"])
print("改善建議：", result1["suggestion"])

assert result1["name"] == "手肘彎曲過多"
assert result1["suggestion"]

# 測試手肘過直
result2 = get_error_feedback("elbow_too_straight")

print("\n錯誤名稱：", result2["name"])
print("改善建議：", result2["suggestion"])

assert result2["name"] == "手肘過直"
assert result2["suggestion"]

# 測試未知錯誤
result3 = get_error_feedback("unknown_error")

assert result3["name"] == "unknown_error"
assert result3["suggestion"]

print("\n✅ 動作改善建議測試全部通過！")
