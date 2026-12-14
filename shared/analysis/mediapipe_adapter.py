
from analysis.angles import calculate_angle

# MediaPipe Pose 的六個關鍵點索引
LANDMARK_IDS = {
    "left_shoulder": 11,
    "right_shoulder": 12,
    "left_elbow": 13,
    "right_elbow": 14,
    "left_wrist": 15,
    "right_wrist": 16,
}


def get_arm_angles(landmarks, min_visibility=0.5):
    """
    接收 MediaPipe Pose 的 33 個 landmarks，
    計算左右手肘角度。

    landmarks: MediaPipe 的 landmark 清單
    min_visibility: 關鍵點最低可見度門檻

    回傳：
    {
        "left_elbow_angle": float 或 None,
        "right_elbow_angle": float 或 None
    }
    """

    def get_point(name):
        index = LANDMARK_IDS[name]

        if landmarks is None or len(landmarks) <= index:
            return None

        landmark = landmarks[index]

        if getattr(landmark, "visibility", 1.0) < min_visibility:
            return None

        return (landmark.x, landmark.y)

    def arm_angle(side):
        shoulder = get_point(f"{side}_shoulder")
        elbow = get_point(f"{side}_elbow")
        wrist = get_point(f"{side}_wrist")

        if shoulder is None or elbow is None or wrist is None:
            return None

        return calculate_angle(shoulder, elbow, wrist)

    return {
        "left_elbow_angle": arm_angle("left"),
        "right_elbow_angle": arm_angle("right"),
    }
