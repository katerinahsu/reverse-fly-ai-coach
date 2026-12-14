
import sqlite3
from unittest.mock import patch

import pytest

from backend.analyzer_manager import AnalyzerManager


def test_frame_sequence():
    manager = AnalyzerManager()
    user_id = "test_user"
    session_id = 1

    manager.start(user_id, session_id)

    # 模擬未完成動作，不需要寫入資料庫
    fake_result = {
        "side": "left",
        "progress": 0.5,
        "count": 0,
        "completed_rep": False,
        "tracking_interrupted": False,
        "rep_result": None
    }

    with patch(
        "backend.analyzer_manager.save_completed_rep",
        return_value=None
    ):
        # 第一個影格
        result = manager.update_and_save(
            user_id, session_id, None, frame_id=1
        )
        assert result["saved_rep_id"] is None
        assert manager._last_frame_ids[(user_id, session_id)] == 1

        # 重複影格應被拒絕
        with pytest.raises(ValueError):
            manager.update_and_save(
                user_id, session_id, None, frame_id=1
            )

        # 過期影格應被拒絕
        with pytest.raises(ValueError):
            manager.update_and_save(
                user_id, session_id, None, frame_id=0
            )

        # 下一個有效影格
        manager.update_and_save(
            user_id, session_id, None, frame_id=2
        )

        assert manager._last_frame_ids[(user_id, session_id)] == 2


def test_failed_save_does_not_advance_frame_id():
    manager = AnalyzerManager()
    user_id = "test_user"
    session_id = 2

    manager.start(user_id, session_id)

    # 模擬資料庫寫入失敗
    with patch(
        "backend.analyzer_manager.save_completed_rep",
        side_effect=sqlite3.OperationalError("模擬寫入失敗")
    ):
        with pytest.raises(sqlite3.OperationalError):
            manager.update_and_save(
                user_id, session_id, None, frame_id=5
            )

    # 失敗的影格不能算成功處理
    assert manager._last_frame_ids[(user_id, session_id)] == -1


def test_stop_clears_frame_sequence():
    manager = AnalyzerManager()
    manager.start("test_user", 3)

    manager.stop("test_user", 3)

    assert ("test_user", 3) not in manager._last_frame_ids
