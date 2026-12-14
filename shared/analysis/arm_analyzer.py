
from analysis.mediapipe_adapter import get_arm_angles
from analysis.action_checker import check_elbow_angle


def analyze_arms(landmarks):
    """
    接收 MediaPipe Pose 關鍵點，
    計算左右手肘角度並判定動作。

    回傳左右手各自的角度、狀態及提示。
    """

    angles = get_arm_angles(landmarks)

    left_result = check_elbow_angle(
        angles["left_elbow_angle"]
    )

    right_result = check_elbow_angle(
        angles["right_elbow_angle"]
    )

    return {
        "left": {
            "angle": angles["left_elbow_angle"],
            "status": left_result["status"],
            "message": left_result["message"]
        },
        "right": {
            "angle": angles["right_elbow_angle"],
            "status": right_result["status"],
            "message": right_result["message"]
        }
    }

def evaluate_overall_posture(arm_results):
    """
    根據左右手臂的分析結果，
    判斷整體姿勢狀態。
    """

    left_status = arm_results["left"]["status"]
    right_status = arm_results["right"]["status"]

    statuses = (left_status, right_status)

    if "unreadable" in statuses:
        return {
            "status": "unreadable",
            "message": "部分手臂無法辨識，請調整拍攝位置"
        }

    if "incorrect" in statuses:
        return {
            "status": "incorrect",
            "message": "偵測到手臂姿勢錯誤，請依照左右手提示調整"
        }

    return {
        "status": "correct",
        "message": "左右手肘角度均符合設定"
    }
