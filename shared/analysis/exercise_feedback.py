
# 錯誤類型對應的改善建議
ERROR_FEEDBACK = {
    "elbow_too_bent": {
        "name": "手肘彎曲過多",
        "suggestion": (
            "保持手肘適度彎曲，抬起啞鈴時避免"
            "持續彎曲手肘，讓動作變成划船。"
        )
    },
    "elbow_too_straight": {
        "name": "手肘過直",
        "suggestion": (
            "保持手肘微彎，不要刻意將手臂完全打直，"
            "並以可控制的重量完成動作。"
        )
    }
}


def get_error_feedback(error_type):
    """根據錯誤代碼取得中文名稱及改善建議。"""

    if error_type in ERROR_FEEDBACK:
        return ERROR_FEEDBACK[error_type].copy()

    return {
        "name": error_type,
        "suggestion": "目前沒有對應的改善建議，請確認動作。"
    }

