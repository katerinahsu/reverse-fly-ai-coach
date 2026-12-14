
from database.workout_report import get_workout_report


def test_workout_report():
    report = get_workout_report(6)

    print("\n===== 俯身飛鳥完整訓練報告 =====")
    print("訓練 ID：", report["session_id"])
    print("使用者：", report["user_id"])
    print("訓練日期：", report["started_at"])
    print("完成組數：", report["completed_sets"])
    print("總動作次數：", report["total_reps"])
    print("訓練秒數：", report["duration_seconds"])
    print("錯誤事件數：", report["error_count"])
    print("已分析動作數：", report["analyzed_reps"])
    print("錯誤動作數：", report["incorrect_reps"])
    print("錯誤率：", report["error_rate"], "%")

    print("\n===== 每次動作詳細結果 =====")

    for rep in report["reps"]:

        if rep["status"] == "correct":
            status_text = "正確"

        elif rep["status"] == "incorrect":
            status_text = "錯誤"

        else:
            status_text = "無法判讀"

        errors = "、".join(rep["errors"]) or "無"

        print(
            f"第 {rep['rep_number']} 次動作："
            f"{status_text}，錯誤類型：{errors}"
        )

    assert report["session_id"] == 6
    assert report["analyzed_reps"] == 2
    assert report["incorrect_reps"] == 2
    assert report["error_rate"] == 100.0

    print("\n✅ 完整訓練報告測試通過！")
