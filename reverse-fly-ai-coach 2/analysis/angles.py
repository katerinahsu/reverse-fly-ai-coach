
import numpy as np


def calculate_angle(shoulder, elbow, wrist):
    """
    計算肩膀、手肘、手腕三點形成的手肘角度。

    參數：
    shoulder：肩膀座標 (x, y) 或 (x, y, z)
    elbow：手肘座標 (x, y) 或 (x, y, z)
    wrist：手腕座標 (x, y) 或 (x, y, z)

    回傳：
    手肘角度（0～180 度）
    """

    # 1. 將座標轉換成 NumPy 陣列
    shoulder = np.asarray(shoulder, dtype=float)
    elbow = np.asarray(elbow, dtype=float)
    wrist = np.asarray(wrist, dtype=float)

    # 2. 建立兩個向量（與老師 W4 相同）
    upper_arm = shoulder - elbow
    forearm = wrist - elbow

    # 3. 計算兩個向量的長度乘積
    length_product = (
        np.linalg.norm(upper_arm)
        * np.linalg.norm(forearm)
    )

    # 避免座標重疊造成除以零
    if not np.isfinite(length_product) or length_product <= 1e-12:
        return None

    # 4. 使用向量內積計算夾角
    cosine = np.dot(upper_arm, forearm) / length_product

    # 避免浮點數誤差
    cosine = np.clip(cosine, -1.0, 1.0)

    # 5. 將弧度轉換成角度
    angle_deg = np.degrees(np.arccos(cosine))

    return float(angle_deg)
