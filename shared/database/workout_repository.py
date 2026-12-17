"""SQLite repository for reverse-fly workout sessions and repetitions."""

import sqlite3
from contextlib import closing
from datetime import datetime

if __package__:
    from .paths import DB_PATH
else:
    from paths import DB_PATH


def _ensure_database():
    if not DB_PATH.is_file():
        raise FileNotFoundError(f"資料庫不存在：{DB_PATH}")


def save_workout(user_id, started_at, completed_sets, total_reps,
                 duration_seconds, error_count):
    """儲存一筆訓練紀錄，回傳紀錄 ID。"""
    _ensure_database()

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        with conn:
            cursor = conn.execute("""
                INSERT INTO workout_sessions (
                    user_id, started_at, completed_sets,
                    total_reps, duration_seconds, error_count
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (user_id, started_at, completed_sets, total_reps,
                  duration_seconds, error_count))
            session_id = cursor.lastrowid
    return session_id


def get_workout_history(user_id):
    """查詢指定使用者的所有訓練紀錄。"""
    _ensure_database()

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT session_id, started_at, completed_sets,
                   total_reps, duration_seconds, error_count
            FROM workout_sessions
            WHERE user_id = ?
            ORDER BY started_at DESC, session_id DESC
        """, (user_id,)).fetchall()
        return [dict(row) for row in rows]


def save_exercise_error(session_id, occurred_at, error_type, description=None):
    """新增錯誤事件，並同步訓練的錯誤事件總數。"""
    _ensure_database()

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        with conn:
            cursor = conn.execute("""
                INSERT INTO exercise_errors (
                    session_id, occurred_at, error_type, description
                ) VALUES (?, ?, ?, ?)
            """, (session_id, occurred_at, error_type, description))
            error_id = cursor.lastrowid

            conn.execute("""
                UPDATE workout_sessions
                SET error_count = (
                    SELECT COUNT(*) FROM exercise_errors WHERE session_id = ?
                )
                WHERE session_id = ?
            """, (session_id, session_id))
    return error_id


def get_error_statistics(session_id):
    """統計指定訓練的各類錯誤事件數。"""
    _ensure_database()

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT error_type, COUNT(*) AS error_count
            FROM exercise_errors
            WHERE session_id = ?
            GROUP BY error_type
            ORDER BY error_count DESC, error_type
        """, (session_id,)).fetchall()
        return [dict(row) for row in rows]


def sync_error_count(session_id):
    """依照錯誤事件明細，重新計算指定訓練的錯誤事件總數。"""
    _ensure_database()

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        with conn:
            session = conn.execute("""
                SELECT session_id FROM workout_sessions WHERE session_id = ?
            """, (session_id,)).fetchone()
            if session is None:
                raise ValueError(f"找不到訓練紀錄：{session_id}")

            total_errors = conn.execute("""
                SELECT COUNT(*) FROM exercise_errors WHERE session_id = ?
            """, (session_id,)).fetchone()[0]

            conn.execute("""
                UPDATE workout_sessions SET error_count = ?
                WHERE session_id = ?
            """, (total_errors, session_id))
    return total_errors


def save_exercise_rep(session_id, rep_number, is_correct):
    """舊版介面：True/False 轉為 correct/incorrect，不支援 unreadable。"""
    _ensure_database()

    if type(rep_number) is not int or rep_number < 1:
        raise ValueError("動作編號必須是正整數")
    if not isinstance(is_correct, bool):
        raise ValueError("is_correct 必須是 True 或 False")

    status = "correct" if is_correct else "incorrect"

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        with conn:
            cursor = conn.execute("""
                INSERT INTO exercise_reps (
                    session_id, rep_number, is_correct, status
                ) VALUES (?, ?, ?, ?)
            """, (session_id, rep_number, int(is_correct), status))
            rep_id = cursor.lastrowid
    return rep_id


def get_session_error_rate(session_id):
    """只以可判讀次數計算錯誤率；完全無可判讀資料時回傳 None。"""
    _ensure_database()

    with closing(sqlite3.connect(DB_PATH)) as conn:
        session = conn.execute("""
            SELECT session_id FROM workout_sessions WHERE session_id = ?
        """, (session_id,)).fetchone()
        if session is None:
            raise ValueError(f"找不到訓練紀錄：{session_id}")

        total_reps, correct_reps, incorrect_reps, unreadable_reps = conn.execute("""
            SELECT
                COUNT(*) AS total_reps,
                COALESCE(SUM(CASE WHEN status = 'correct' THEN 1 ELSE 0 END), 0),
                COALESCE(SUM(CASE WHEN status = 'incorrect' THEN 1 ELSE 0 END), 0),
                COALESCE(SUM(CASE WHEN status = 'unreadable' THEN 1 ELSE 0 END), 0)
            FROM exercise_reps
            WHERE session_id = ?
        """, (session_id,)).fetchone()

    readable_reps = correct_reps + incorrect_reps
    error_rate = (
        round(incorrect_reps / readable_reps * 100, 2)
        if readable_reps > 0 else None
    )
    return {
        "session_id": session_id,
        "total_reps": total_reps,
        "correct_reps": correct_reps,
        "incorrect_reps": incorrect_reps,
        "unreadable_reps": unreadable_reps,
        "readable_reps": readable_reps,
        "error_rate": error_rate,
    }


def save_rep_result(session_id, rep_number, errors, status=None):
    """以單一交易儲存動作、錯誤事件並同步錯誤總數。"""
    _ensure_database()

    if type(rep_number) is not int or rep_number < 1:
        raise ValueError("動作編號必須是正整數")
    if not isinstance(errors, (list, tuple, set)):
        raise ValueError("errors 必須是錯誤類型清單")
    if not all(isinstance(e, str) and e.strip() for e in errors):
        raise ValueError("錯誤類型必須是非空白文字")

    unique_errors = sorted(set(errors))
    if status is None:
        status = "incorrect" if unique_errors else "correct"
    if status not in ("correct", "incorrect", "unreadable"):
        raise ValueError("不支援的動作判定狀態")
    if status == "correct" and unique_errors:
        raise ValueError("正確動作不能包含錯誤類型")
    if status == "incorrect" and not unique_errors:
        raise ValueError("錯誤動作必須提供錯誤類型")
    if status == "unreadable" and unique_errors:
        raise ValueError("無法判讀的動作不能包含確認的錯誤")

    # 舊欄位暫時保留；unreadable 在 is_correct 中為 0，正式判斷請看 status。
    is_correct = int(status == "correct")

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        with conn:
            cursor = conn.execute("""
                INSERT INTO exercise_reps (
                    session_id, rep_number, is_correct, status
                ) VALUES (?, ?, ?, ?)
            """, (session_id, rep_number, is_correct, status))
            rep_id = cursor.lastrowid

            for error_type in unique_errors:
                conn.execute("""
                    INSERT INTO exercise_errors (
                        session_id, rep_id, occurred_at, error_type, description
                    ) VALUES (?, ?, ?, ?, ?)
                """, (
                    session_id, rep_id,
                    datetime.now().isoformat(timespec="seconds"),
                    error_type, None,
                ))

            conn.execute("""
                UPDATE workout_sessions
                SET error_count = (
                    SELECT COUNT(*) FROM exercise_errors WHERE session_id = ?
                )
                WHERE session_id = ?
            """, (session_id, session_id))
    return rep_id

def save_rep_result_for_user(
    user_id,
    session_id,
    rep_number,
    errors,
    status=None
):
    """
    驗證訓練紀錄擁有者，並在同一交易中儲存動作結果。
    """

    _ensure_database()

    if type(rep_number) is not int or rep_number < 1:
        raise ValueError("動作編號必須是正整數")

    if not isinstance(errors, (list, tuple, set)):
        raise ValueError("errors 必須是錯誤類型清單")

    if not all(
        isinstance(error, str) and error.strip()
        for error in errors
    ):
        raise ValueError("錯誤類型必須是非空白文字")

    unique_errors = sorted(set(errors))

    if status is None:
        status = "incorrect" if unique_errors else "correct"

    if status not in ("correct", "incorrect", "unreadable"):
        raise ValueError("不支援的動作判定狀態")

    if status == "correct" and unique_errors:
        raise ValueError("正確動作不能包含錯誤類型")

    if status == "incorrect" and not unique_errors:
        raise ValueError("錯誤動作必須提供錯誤類型")

    if status == "unreadable" and unique_errors:
        raise ValueError("無法判讀的動作不能包含確認的錯誤")

    is_correct = int(status == "correct")

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")

        # 一開始就取得寫入交易鎖，避免檢查後資料被其他交易更改
        conn.execute("BEGIN IMMEDIATE")

        try:
            row = conn.execute("""
                SELECT session_id
                FROM workout_sessions
                WHERE session_id = ? AND user_id = ?
            """, (session_id, user_id)).fetchone()

            if row is None:
                raise LookupError("找不到此訓練紀錄")

            cursor = conn.execute("""
                INSERT INTO exercise_reps (
                    session_id, rep_number, is_correct, status
                ) VALUES (?, ?, ?, ?)
            """, (
                session_id,
                rep_number,
                is_correct,
                status
            ))

            rep_id = cursor.lastrowid

            for error_type in unique_errors:
                conn.execute("""
                    INSERT INTO exercise_errors (
                        session_id,
                        rep_id,
                        occurred_at,
                        error_type,
                        description
                    ) VALUES (?, ?, ?, ?, ?)
                """, (
                    session_id,
                    rep_id,
                    datetime.now().isoformat(timespec="seconds"),
                    error_type,
                    None
                ))

            conn.execute("""
                UPDATE workout_sessions
                SET error_count = (
                    SELECT COUNT(*)
                    FROM exercise_errors
                    WHERE session_id = ?
                )
                WHERE session_id = ?
            """, (session_id, session_id))

            conn.commit()
            return rep_id

        except Exception:
            conn.rollback()
            raise
