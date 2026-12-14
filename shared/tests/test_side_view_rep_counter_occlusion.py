from types import SimpleNamespace
from analysis.side_view_rep_counter import SideViewRepCounter


def point(x=0.0, y=0.0, visibility=1.0):
    return SimpleNamespace(x=x, y=y, visibility=visibility)


def landmarks(position):
    values = [point() for _ in range(33)]
    values[11] = point(0, 0, 0.95)
    values[23] = point(0, 1, 0.95)
    for index in (12, 14, 24):
        values[index] = point(0, 0, 0.2)
    if position == "down":
        values[13] = point(0, 0.5, 0.95)
    elif position == "up":
        values[13] = point(1, 0, 0.95)
    elif position == "missing":
        values[13] = point(0, 0.5, 0.1)
    else:
        raise ValueError(position)
    return values


counter = SideViewRepCounter(max_missing_frames=3)

# 完成第一下，確認正常計次。
for position in ("down", "up", "down"):
    result = counter.update(landmarks(position))
assert result["count"] == 1 and result["completed_rep"]

# 第二下剛抬起就遺失 3 幀，這一下必須取消。
counter.update(landmarks("up"))
for i in range(3):
    result = counter.update(landmarks("missing"))
    print(f"遺失影格 {i + 1}：", result)
assert result["tracking_interrupted"] is True
assert result["count"] == 1

result = counter.update(landmarks("down"))
assert result["count"] == 1 and not result["completed_rep"]

# 重新完成一個週期才應增加次數。
counter.update(landmarks("up"))
result = counter.update(landmarks("down"))
assert result["count"] == 2 and result["completed_rep"]

print("✅ 遮擋中斷保護與正常計次測試通過！")
