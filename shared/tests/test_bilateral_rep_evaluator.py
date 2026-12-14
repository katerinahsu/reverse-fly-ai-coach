
from analysis.bilateral_rep_evaluator import BilateralRepEvaluator


def frame(left_angle, left_status, right_angle, right_status):
    return {
        "left": {
            "angle": left_angle,
            "status": left_status
        },
        "right": {
            "angle": right_angle,
            "status": right_status
        }
    }


evaluator = BilateralRepEvaluator(
    min_consecutive_frames=3,
    min_valid_ratio=0.7
)

print("===== 雙手單次動作評估測試 =====")

# 第 1 次：左右手都正確
for _ in range(10):
    evaluator.update(frame(160, "correct", 165, "correct"))

result1 = evaluator.finish_rep()
print("第 1 次：", result1)

assert result1["status"] == "correct"
assert result1["valid_ratio"] == 1.0

# 第 2 次：左手連續彎曲過多
for _ in range(10):
    evaluator.update(frame(120, "incorrect", 165, "correct"))

result2 = evaluator.finish_rep()
print("第 2 次：", result2)

assert result2["status"] == "incorrect"
assert result2["errors"] == ["left_elbow_too_bent"]

# 第 3 次：大多數影格無法辨識
for _ in range(8):
    evaluator.update(frame(None, "unreadable", 165, "correct"))

for _ in range(2):
    evaluator.update(frame(160, "correct", 165, "correct"))

result3 = evaluator.finish_rep()
print("第 3 次：", result3)

assert result3["status"] == "unreadable"
assert result3["errors"] == []

print("✅ 雙手單次動作評估測試全部通過！")
