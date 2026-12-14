
def calculate_error_rate(total_reps, incorrect_reps):
    """計算錯誤動作比例，回傳百分比。"""

    if not isinstance(total_reps, int) or isinstance(total_reps, bool):
        raise ValueError("總動作次數必須是整數")

    if not isinstance(incorrect_reps, int) or isinstance(incorrect_reps, bool):
        raise ValueError("錯誤動作次數必須是整數")

    if total_reps < 0 or incorrect_reps < 0:
        raise ValueError("動作次數不能是負數")

    if incorrect_reps > total_reps:
        raise ValueError("錯誤動作次數不能大於總次數")

    if total_reps == 0:
        return 0.0

    return round(incorrect_reps / total_reps * 100, 2)
