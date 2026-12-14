
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from database.user_progress import get_user_progress


TAIPEI = ZoneInfo("Asia/Taipei")


def get_home_stats(user_id, db_path=None):
    """計算使用者個人首頁統計資料。"""

    records = get_user_progress(user_id, db_path)

    training_dates = set()
    total_reps = 0

    for record in records:
        total_reps += record["total_reps"]

        # 有完成動作才計入訓練天數
        if record["total_reps"] <= 0:
            continue

        started_at = datetime.fromisoformat(
            record["started_at"].replace("Z", "+00:00")
        )

        # 舊資料若沒有時區，暫時視為 UTC
        if started_at.tzinfo is None:
            started_at = started_at.replace(
                tzinfo=timezone.utc
            )

        local_date = started_at.astimezone(
            TAIPEI
        ).date()

        training_dates.add(local_date)

    # 最長連續訓練天數
    longest_streak = 0
    streak = 0
    previous_date = None

    for day in sorted(training_dates):
        if (
            previous_date is not None
            and day - previous_date == timedelta(days=1)
        ):
            streak += 1
        else:
            streak = 1

        longest_streak = max(longest_streak, streak)
        previous_date = day

    # 目前連續訓練天數
    today = datetime.now(TAIPEI).date()

    current_streak = 0

    # 今天還沒訓練，不立即中斷昨天的紀錄
    if today in training_dates:
        cursor = today
    else:
        cursor = today - timedelta(days=1)

    while cursor in training_dates:
        current_streak += 1
        cursor -= timedelta(days=1)

    return {
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "total_training_days": len(training_dates),
        "total_sessions": len(records),
        "total_reps": total_reps
    }
