
from analysis.side_view_rep_evaluator import SideViewRepEvaluator


def frame(angle=None, status="unreadable"):
    return {
        "angle": angle,
        "status": status
    }


evaluator = SideViewRepEvaluator()

print("===== 側面單次動作品質測試 =====")

# 第一次：10 個影格都正確
for _ in range(10):
    evaluator.update(frame(160, "correct"))

result1 = evaluator.finish_rep()
print("第 1 次：", result1)

assert result1["status"] == "correct"

# 第二次：連續 3 個影格手肘過度彎曲
for _ in range(3):
    evaluator.update(frame(120, "incorrect"))

for _ in range(7):
    evaluator.update(frame(160, "correct"))

result2 = evaluator.finish_rep()
print("第 2 次：", result2)

assert result2["status"] == "incorrect"
assert result2["errors"] == ["elbow_too_bent"]

# 第三次：80% 的影格無法辨識
for _ in range(8):
    evaluator.update(frame())

for _ in range(2):
    evaluator.update(frame(160, "correct"))

result3 = evaluator.finish_rep()
print("第 3 次：", result3)

assert result3["status"] == "unreadable"
assert result3["valid_ratio"] == 0.2

print("✅ 側面動作品質評估測試全部通過！")
