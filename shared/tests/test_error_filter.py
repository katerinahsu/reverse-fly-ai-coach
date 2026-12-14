
from analysis.error_filter import ErrorFilter

# 相同錯誤需要連續 3 個影格才成立
filter_ = ErrorFilter(min_consecutive_frames=3)

# 測試 1：只有一個錯誤影格
filter_.update("elbow_too_bent")
filter_.update(None)

assert filter_.get_confirmed_errors() == []
print("✅ 單一異常影格已成功過濾")

# 測試 2：連續三個影格出現相同錯誤
for _ in range(3):
    filter_.update("elbow_too_bent")

assert filter_.get_confirmed_errors() == ["elbow_too_bent"]
print("✅ 連續三個錯誤影格成功確認")

# 測試 3：重設後不保留上一個動作的錯誤
filter_.reset()

assert filter_.get_confirmed_errors() == []
print("✅ 重設功能正常")

# 測試 4：不同錯誤交替出現，不應確認
for error in [
    "elbow_too_bent",
    "elbow_too_straight",
    "elbow_too_bent",
    None
]:
    filter_.update(error)

assert filter_.get_confirmed_errors() == []
print("✅ 不同錯誤交替出現時不會誤判")

print("\n✅ 動作防誤判測試全部通過！")
