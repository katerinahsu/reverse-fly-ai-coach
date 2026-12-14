
import pytest

from backend.landmark_converter import convert_landmarks
from analysis.side_view_workout_analyzer import (
    SideViewWorkoutAnalyzer
)


def make_landmarks():
    """產生 33 個模擬 MediaPipe 關鍵點。"""
    return [
        {
            "x": 0.5,
            "y": 0.5,
            "visibility": 0.99
        }
        for _ in range(33)
    ]


def test_landmark_conversion():
    data = make_landmarks()

    result = convert_landmarks(data)

    assert len(result) == 33
    assert result[0].x == 0.5
    assert result[0].y == 0.5
    assert result[0].visibility == 0.99

    print("✅ JSON 關鍵點轉換成功")


def test_invalid_landmark_count():
    data = make_landmarks()[:20]

    with pytest.raises(ValueError):
        convert_landmarks(data)

    print("✅ 不足 33 個關鍵點會被拒絕")


def test_invalid_visibility():
    data = make_landmarks()
    data[11]["visibility"] = 1.5

    with pytest.raises(ValueError):
        convert_landmarks(data)

    print("✅ 無效可見度會被拒絕")


def test_analyzer_accepts_converted_landmarks():
    data = make_landmarks()

    landmarks = convert_landmarks(data)

    analyzer = SideViewWorkoutAnalyzer()
    result = analyzer.update(landmarks)

    assert isinstance(result, dict)
    assert "count" in result
    assert "progress" in result
    assert "completed_rep" in result
    assert "rep_result" in result

    print("✅ 動作分析器可接收轉換後的資料")
