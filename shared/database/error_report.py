
import sqlite3
from contextlib import closing
from analysis.exercise_feedback import get_error_feedback

from database.workout_repository import (
    DB_PATH,
    get_session_error_rate
)

ERROR_NAMES = {
    "elbow_too_bent": "手肘彎曲過多",
    "elbow_too_straight": "手肘過直"
}


def get_session_error_report(session_id):
    """產生指定訓練的動作錯誤分析報表。"""

    # 取得整體動作錯誤率
    stats = get_session_error_rate(session_id)

    # 查詢每次動作與對應的錯誤
    with closing(sqlite3.connect(DB_PATH)) as conn, conn:
        conn.row_factory = sqlite3.Row

        
        rows = conn.execute("""
            SELECT
                r.rep_number,
                r.status,
                e.error_type
            FROM exercise_reps AS r
            LEFT JOIN exercise_errors AS e
                ON r.rep_id = e.rep_id
            WHERE r.session_id = ?
            ORDER BY r.rep_number, e.error_type
        """, (session_id,)).fetchall()

    # 將相同動作的錯誤合併
    reps = {}

    for row in rows:
        number = row["rep_number"]

        if number not in reps:
            reps[number] = {
                "rep_number": number,
                "status": row["status"],
                "errors": []
            }

       
        if row["error_type"]:
            feedback = get_error_feedback(row["error_type"])

            reps[number]["errors"].append(
                feedback["name"]
            )

            reps[number].setdefault(
                "suggestions", []
            ).append(
                feedback["suggestion"]
            )


    
    return {
        "session_id": session_id,
        "total_reps": stats["total_reps"],
        "correct_reps": stats["correct_reps"],
        "incorrect_reps": stats["incorrect_reps"],
        "unreadable_reps": stats["unreadable_reps"],
        "readable_reps": stats["readable_reps"],
        "error_rate": stats["error_rate"],
        "reps": list(reps.values())
    }

