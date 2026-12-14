
from database.error_report import get_session_error_report


def test_feedback_report():
    report = get_session_error_report(6)

    print("\n===== 俯身飛鳥改善建議報表 =====")

    for rep in report["reps"]:
        print(f"\n第 {rep['rep_number']} 次動作")

        if rep["status"] == "correct":
            print("動作正確")

        elif rep["status"] == "incorrect":
            print("動作錯誤")
            print("錯誤類型：", "、".join(rep["errors"]))

            for suggestion in rep.get("suggestions", []):
                print("改善建議：", suggestion)

        else:
            print("動作無法判讀")

    assert len(report["reps"]) == 2
    assert len(report["reps"][0]["suggestions"]) == 1
    assert len(report["reps"][1]["suggestions"]) == 2

    print("\n✅ 改善建議報表測試通過！")
