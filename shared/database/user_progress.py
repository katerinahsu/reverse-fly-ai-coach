
import sqlite3
from contextlib import closing
from pathlib import Path

from database.workout_repository import DB_PATH


def get_user_progress(user_id, db_path=None):
    """取得指定使用者的每次訓練成績趨勢。"""

    path = Path(db_path) if db_path is not None else DB_PATH

    if not path.is_file():
        raise FileNotFoundError(f"資料庫不存在：{path}")

    with closing(sqlite3.connect(path)) as conn:
        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT
                s.session_id,
                s.started_at,
                s.completed_sets,
                s.total_reps,

                COUNT(r.rep_id) AS evaluated_reps,

                COALESCE(SUM(
                    CASE WHEN r.status = 'correct'
                    THEN 1 ELSE 0 END
                ), 0) AS correct_reps,

                COALESCE(SUM(
                    CASE WHEN r.status = 'incorrect'
                    THEN 1 ELSE 0 END
                ), 0) AS incorrect_reps,

                COALESCE(SUM(
                    CASE WHEN r.status = 'unreadable'
                    THEN 1 ELSE 0 END
                ), 0) AS unreadable_reps

            FROM workout_sessions AS s

            LEFT JOIN exercise_reps AS r
                ON s.session_id = r.session_id

            WHERE s.user_id = ?

            GROUP BY s.session_id

            ORDER BY s.started_at ASC, s.session_id ASC
        """, (user_id,)).fetchall()

    progress = []

    for row in rows:
        correct = row["correct_reps"]
        incorrect = row["incorrect_reps"]
        readable = correct + incorrect

        error_rate = (
            round(incorrect / readable * 100, 2)
            if readable > 0 else None
        )

        accuracy = (
            round(correct / readable * 100, 2)
            if readable > 0 else None
        )

        progress.append({
            "session_id": row["session_id"],
            "date": row["started_at"][:10],
            "started_at": row["started_at"],
            "completed_sets": row["completed_sets"],
            "total_reps": row["total_reps"],
            "evaluated_reps": row["evaluated_reps"],
            "correct_reps": correct,
            "incorrect_reps": incorrect,
            "unreadable_reps": row["unreadable_reps"],
            "error_rate": error_rate,
            "accuracy": accuracy
        })

    return progress
