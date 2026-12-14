
from types import SimpleNamespace

from analysis.side_view_rep_counter import SideViewRepCounter


def point(x=0.0, y=0.0, visibility=1.0):
    return SimpleNamespace(
        x=x,
        y=y,
        visibility=visibility
    )


def make_landmarks(position):
    landmarks = [point() for _ in range(33)]

    # 左側作為主要分析側
    landmarks[11] = point(0.0, 0.0, 0.95)
    landmarks[23] = point(0.0, 1.0, 0.95)

    # 右側可見度不足
    landmarks[12] = point(0.0, 0.0, 0.2)
    landmarks[14] = point(0.0, 0.0, 0.2)
    landmarks[24] = point(0.0, 1.0, 0.2)

    if position == "down":
        landmarks[13] = point(0.0, 0.5, 0.95)
    elif position == "up":
        landmarks[13] = point(1.0, 0.0, 0.95)
    else:
        raise ValueError("不支援的位置")

    return landmarks


counter = SideViewRepCounter()

sequence = [
    "down",
    "up",
    "down",
    "up",
    "down"
]

print("===== 側面俯身飛鳥自動計次測試 =====")

for position in sequence:
    result = counter.update(
        make_landmarks(position)
    )

    print(
        f"位置：{position}, "
        f"進度：{result['progress']}, "
        f"總次數：{result['count']}, "
        f"剛完成：{result['completed_rep']}"
    )

assert counter.counter.count == 2

print("✅ 側面動作自動計次測試通過！")

