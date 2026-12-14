from database.error_report import get_session_error_report


def test_unreadable_report(mixed_session):
    report = get_session_error_report(mixed_session)

    print("===== 三種動作狀態報表 =====")

    for rep in report["reps"]:
        status = rep["status"]

        if status == "correct":
            label = "正確"
        elif status == "incorrect":
            label = "錯誤"
        else:
            label = "無法判讀"

        print(f"第 {rep['rep_number']} 次動作：{label}")

        if status == "incorrect":
            print("錯誤原因：", "、".join(rep["errors"]))

            for suggestion in rep.get("suggestions", []):
                print("改善建議：", suggestion)

    assert [rep["status"] for rep in report["reps"]] == [
        "correct",
        "incorrect",
        "unreadable"
    ]

    assert report["error_rate"] == 50.0

    print("✅ 三種動作狀態報表測試通過！")
