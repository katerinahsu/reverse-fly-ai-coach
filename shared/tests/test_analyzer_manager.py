
import pytest

from backend.analyzer_manager import AnalyzerManager


def make_landmarks():
    """產生無法形成有效姿態的模擬關鍵點。"""
    from types import SimpleNamespace

    return [
        SimpleNamespace(
            x=0.5,
            y=0.5,
            visibility=0.99
        )
        for _ in range(33)
    ]


def test_different_users_are_independent():
    manager = AnalyzerManager()

    manager.start("user_a", 1)
    manager.start("user_b", 2)

    # 兩位使用者分別分析一個影格
    result_a = manager.update(
        "user_a", 1, make_landmarks()
    )
    result_b = manager.update(
        "user_b", 2, make_landmarks()
    )

    assert result_a["count"] == 0
    assert result_b["count"] == 0

    # 確認兩個訓練使用不同分析器
    assert (
        manager._analyzers[("user_a", 1)]
        is not manager._analyzers[("user_b", 2)]
    )


def test_same_user_different_sessions():
    manager = AnalyzerManager()

    manager.start("user_a", 1)
    manager.start("user_a", 2)

    assert len(manager._analyzers) == 2

    manager.stop("user_a", 1)

    # 結束第一筆訓練後，第二筆仍然存在
    assert ("user_a", 1) not in manager._analyzers
    assert ("user_a", 2) in manager._analyzers


def test_duplicate_start_is_rejected():
    manager = AnalyzerManager()

    manager.start("user_a", 1)

    with pytest.raises(ValueError):
        manager.start("user_a", 1)


def test_unstarted_session_is_rejected():
    manager = AnalyzerManager()

    with pytest.raises(LookupError):
        manager.update(
            "user_a", 99, make_landmarks()
        )


def test_stop_removes_analyzer():
    manager = AnalyzerManager()

    manager.start("user_a", 1)
    manager.stop("user_a", 1)

    with pytest.raises(LookupError):
        manager.update(
            "user_a", 1, make_landmarks()
        )
