
import math

# MediaPipe Pose 關鍵點編號
LANDMARK_IDS = {
    "left_shoulder": 11,
    "right_shoulder": 12,
    "left_elbow": 13,
    "right_elbow": 14,
    "left_hip": 23,
    "right_hip": 24,
}


def calculate_side_progress(
    landmarks,
    min_visibility=0.5,
    down_angle=15,
    up_angle=85
):
    """
    根據側面拍攝的 MediaPipe 關鍵點，
    估算手臂抬舉進度（0～1）。

    優先選擇肩膀、手肘、髖部
    可見度較高的一側。

    回傳：
    {
        "side": "left" / "right" / None,
        "angle": float / None,
        "progress": float / None
    }
    """

    if up_angle <= down_angle:
        raise ValueError("up_angle 必須大於 down_angle")

    if landmarks is None or len(landmarks) < 25:
        return {
            "side": None,
            "angle": None,
            "progress": None
        }

    candidates = []

    for side in ("left", "right"):
        ids = [
            LANDMARK_IDS[f"{side}_shoulder"],
            LANDMARK_IDS[f"{side}_elbow"],
            LANDMARK_IDS[f"{side}_hip"],
        ]

        points = [landmarks[i] for i in ids]

        visibility = [
            getattr(point, "visibility", 1.0)
            for point in points
        ]

        if not all(
            math.isfinite(v) and v >= min_visibility
            for v in visibility
        ):
            continue

        shoulder, elbow, hip = points

        coords = [
            shoulder.x, shoulder.y,
            elbow.x, elbow.y,
            hip.x, hip.y
        ]

        if not all(math.isfinite(v) for v in coords):
            continue

        arm = (
            elbow.x - shoulder.x,
            elbow.y - shoulder.y
        )

        torso = (
            hip.x - shoulder.x,
            hip.y - shoulder.y
        )

        arm_length = math.hypot(*arm)
        torso_length = math.hypot(*torso)

        if arm_length <= 1e-12 or torso_length <= 1e-12:
            continue

        cosine = (
            arm[0] * torso[0]
            + arm[1] * torso[1]
        ) / (arm_length * torso_length)

        cosine = max(-1.0, min(1.0, cosine))

        angle = math.degrees(math.acos(cosine))

        progress = (angle - down_angle) / (
            up_angle - down_angle
        )

        progress = max(0.0, min(1.0, progress))

        candidates.append({
            "side": side,
            "angle": angle,
            "progress": progress,
            "visibility": min(visibility)
        })

    if not candidates:
        return {
            "side": None,
            "angle": None,
            "progress": None
        }

    # 選擇最低關鍵點可見度較高的一側
    best = max(
        candidates,
        key=lambda item: item["visibility"]
    )

    return {
        "side": best["side"],
        "angle": best["angle"],
        "progress": best["progress"]
    }
