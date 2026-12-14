from database.workout_repository import get_session_error_rate


def test_unreadable_error_rate(mixed_session):
    result = get_session_error_rate(mixed_session)

    print("===== 排除無法判讀動作的錯誤率測試 =====")
    print("總動作次數：", result["total_reps"])
    print("正確動作數：", result["correct_reps"])
    print("錯誤動作數：", result["incorrect_reps"])
    print("無法判讀次數：", result["unreadable_reps"])
    print("可判讀動作數：", result["readable_reps"])
    print("錯誤率：", result["error_rate"], "%")

    assert result["total_reps"] == 3
    assert result["correct_reps"] == 1
    assert result["incorrect_reps"] == 1
    assert result["unreadable_reps"] == 1
    assert result["readable_reps"] == 2
    assert result["error_rate"] == 50.0

    print("✅ 無法判讀動作已正確排除！")
