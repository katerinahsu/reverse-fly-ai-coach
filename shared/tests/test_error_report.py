
from database.error_report import get_session_error_report


def test_error_report():
    # 使用現有的第 6 筆測試訓練資料
    report = get_session_error_report(6)

    print("\n===== 俯身飛鳥錯誤分析報表 =====")
    print("訓練 ID：", report["session_id"])
    print("動作總數：", report["total_reps"])
    print("錯誤動作數：", report["incorrect_reps"])
    print("錯誤率：", report["error_rate"], "%")

    for rep in report["reps"]:
        print(f"\n第 {rep['rep_number']} 次動作")

        if rep["status"] == "correct":
            print("動作正確")

        elif rep["status"] == "incorrect":
            print("動作錯誤")
            print("錯誤類型：", "、".join(rep["errors"]))

        else:
            print("動作無法判讀")

    assert report["session_id"] == 6
    assert report["total_reps"] == 2
    assert report["incorrect_reps"] == 2
    assert report["error_rate"] == 100.0

    print("\n✅ 錯誤分析報表測試通過！")
