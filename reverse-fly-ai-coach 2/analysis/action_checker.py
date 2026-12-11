
# action_checker.py

from math import isfinite

def check_elbow_angle(angle):
    """
    根據手肘角度判斷動作。
    暫定合格範圍：150～170 度。
    """

    # 無法取得有效角度
    if angle is None or not isfinite(angle):
        return {
            "status": "unreadable",
            "message": "無法辨識手肘，請調整拍攝位置"
        }

    # 手肘彎曲過多
    if angle < 150:
        return {
            "status": "incorrect",
            "message": "手肘彎曲過多，請稍微伸直"
        }

    # 手肘過直
    if angle > 170:
        return {
            "status": "incorrect",
            "message": "手肘過直，請保持自然微彎"
        }

    # 符合設定的範圍
    return {
        "status": "correct",
        "message": "手肘角度符合設定"
    }
