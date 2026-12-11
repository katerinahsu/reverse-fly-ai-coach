
import math


def calculate_velocity(
    previous_angle,
    current_angle,
    previous_time,
    current_time
):
    """
    計算角速度，單位：度／秒（deg/s）。

    沿用老師 W6 的角速度計算概念。
    """

    # 1. 確認角度與時間有效
    values = [
        previous_angle,
        current_angle,
        previous_time,
        current_time
    ]

    if any(v is None for v in values):
        return None

    if not all(math.isfinite(float(v)) for v in values):
        return None

    # 2. 計算時間差
    delta_time = current_time - previous_time

    if delta_time <= 0:
        return None

    # 3. 計算角度差
    delta_angle = current_angle - previous_angle

    # 4. 計算角速度
    velocity = delta_angle / delta_time

    return float(velocity)
