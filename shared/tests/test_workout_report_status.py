from database.workout_report import get_workout_report


def test_workout_report_status(mixed_session):
    report = get_workout_report(mixed_session)

    print("===== 完整訓練報告（三種狀態） =====")
    print("訓練 ID：", report["session_id"])
    print("動作總數：", report["total_reps"])
    print("正確動作數：", report["correct_reps"])
    print("錯誤動作數：", report["incorrect_reps"])
    print("無法判讀次數：", report["unreadable_reps"])
    print("可判讀動作數：", report["readable_reps"])
    print("錯誤率：", report["error_rate"], "%")

    print("\n===== 每次動作判定 =====")

    for rep in report["reps"]:
        print(f"第 {rep['rep_number']} 次：{rep['status']}")

    assert report["correct_reps"] == 1
    assert report["incorrect_reps"] == 1
    assert report["unreadable_reps"] == 1
    assert report["readable_reps"] == 2
    assert report["error_rate"] == 50.0

    print("\n✅ 完整訓練報告三種狀態測試通過！")
