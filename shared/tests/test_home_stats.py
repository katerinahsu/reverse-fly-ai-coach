
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

from database.home_stats import get_home_stats


TAIPEI = ZoneInfo("Asia/Taipei")


def make_record(day, reps=10):
    """建立模擬訓練紀錄。"""

    local_time = datetime(
        day.year, day.month, day.day,
        12, 0,
        tzinfo=TAIPEI
    )

    utc_time = local_time.astimezone(timezone.utc)

    return {
        "started_at": utc_time.isoformat(),
        "total_reps": reps
    }


def test_consecutive_training_days():
    """連續三天訓練，應計算為 3 天。"""

    today = datetime.now(TAIPEI).date()

    records = [
        make_record(today - timedelta(days=2)),
        make_record(today - timedelta(days=1)),
        make_record(today)
    ]

    with patch(
        "database.home_stats.get_user_progress",
        return_value=records
    ):
        result = get_home_stats(user_id=1)

    assert result["current_streak"] == 3
    assert result["longest_streak"] == 3
    assert result["total_training_days"] == 3
    assert result["total_sessions"] == 3
    assert result["total_reps"] == 30


def test_multiple_sessions_same_day():
    """同一天訓練兩次，訓練天數只算一天。"""

    today = datetime.now(TAIPEI).date()

    records = [
        make_record(today, reps=10),
        make_record(today, reps=15)
    ]

    with patch(
        "database.home_stats.get_user_progress",
        return_value=records
    ):
        result = get_home_stats(user_id=1)

    assert result["current_streak"] == 1
    assert result["total_training_days"] == 1
    assert result["total_sessions"] == 2
    assert result["total_reps"] == 25


def test_training_streak_interrupted():
    """昨天與今天都沒訓練，連續天數應歸零。"""

    today = datetime.now(TAIPEI).date()

    records = [
        make_record(today - timedelta(days=5)),
        make_record(today - timedelta(days=4)),
        make_record(today - timedelta(days=3))
    ]

    with patch(
        "database.home_stats.get_user_progress",
        return_value=records
    ):
        result = get_home_stats(user_id=1)

    assert result["current_streak"] == 0
    assert result["longest_streak"] == 3
    assert result["total_training_days"] == 3
