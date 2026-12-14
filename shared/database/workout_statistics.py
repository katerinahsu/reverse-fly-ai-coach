
from database.workout_repository import get_workout_history


def get_workout_statistics(user_id):
    """計算指定使用者的累計訓練統計。"""

    # 1. 取得使用者所有歷史紀錄
    history = get_workout_history(user_id)

    # 2. 計算累計訓練次數
    total_sessions = len(history)

    # 3. 累計完成組數
    total_sets = sum(
        workout["completed_sets"] for workout in history
    )

    # 4. 累計完成動作次數
    total_reps = sum(
        workout["total_reps"] for workout in history
    )

    # 5. 累計訓練秒數
    total_duration = sum(
        workout["duration_seconds"] for workout in history
    )

    # 6. 累計錯誤次數
    total_errors = sum(
        workout["error_count"] for workout in history
    )

    # 7. 平均每次訓練時間
    average_duration = (
        total_duration / total_sessions
        if total_sessions > 0 else 0
    )

    # 8. 將統計結果整理成 Dictionary
    return {
        "total_sessions": total_sessions,
        "total_sets": total_sets,
        "total_reps": total_reps,
        "total_duration": total_duration,
        "total_errors": total_errors,
        "average_duration": average_duration
    }
