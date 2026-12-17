
import sqlite3
from contextlib import closing

from database.workout_repository import DB_PATH
from database.error_report import get_session_error_report


def get_workout_report(session_id):
    """取得指定訓練的完整報告。"""

    # 1. 查詢訓練基本資訊
    with closing(sqlite3.connect(DB_PATH)) as conn, conn:
        conn.row_factory = sqlite3.Row

        row = conn.execute("""
            SELECT
                session_id,
                user_id,
                started_at,
                completed_sets,
                total_reps,
                duration_seconds,
                error_count
            FROM workout_sessions
            WHERE session_id = ?
        """, (session_id,)).fetchone()

    if row is None:
        raise ValueError(f"找不到訓練紀錄：{session_id}")

    workout = dict(row)

    # 2. 取得單次動作錯誤分析
    error_report = get_session_error_report(session_id)

    # 3. 組合報告
    return {
        "session_id": workout["session_id"],
        "user_id": workout["user_id"],
        "started_at": workout["started_at"],
        "completed_sets": workout["completed_sets"],
        "total_reps": workout["total_reps"],
        "duration_seconds": workout["duration_seconds"],
        "error_count": workout["error_count"],
        "analyzed_reps": error_report["total_reps"],
        "incorrect_reps": error_report["incorrect_reps"],
        "correct_reps": error_report["correct_reps"],
        "unreadable_reps": error_report["unreadable_reps"],
        "readable_reps": error_report["readable_reps"],
        "error_rate": error_report["error_rate"],
        "reps": error_report["reps"]
    }

