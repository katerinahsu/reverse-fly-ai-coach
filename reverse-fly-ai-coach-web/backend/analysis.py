"""Measure reverse flys, count complete attempts, and score one set."""

from bisect import bisect_left
from contextlib import closing
import math
import os
import statistics
from math import asin, degrees, dist, sqrt

from opencv_mediapipe.vision import iter_pose_frames


from pathlib import Path
import sys

# GitHub checkout shares one directory. Standalone archives include it locally.
_root = Path(__file__).resolve().parents[1]
_shared = _root / "shared"
if not _shared.is_dir():
    _shared = _root.parent / "shared"
if str(_shared) not in sys.path:
    sys.path.insert(0, str(_shared))
from thresholds import (ELBOW_MIN, ELBOW_MAX, TARGET_LIFT, MIN_VISIBILITY,
                        ATTEMPT_RISE, MAX_TRACKING_GAP_SECONDS)


def check_elbow_angle(angle):
    """
    根據手肘角度判斷動作。
    使用 thresholds.csv 中的手肘內夾角範圍。
    """

    # 無法取得有效角度
    if angle is None:
        return {"status": "unreadable", "message": "無法辨識手肘，請調整拍攝位置"}

    # 手肘彎曲過多
    if angle < ELBOW_MIN:
        return {"status": "incorrect", "message": "手肘彎曲過多，請稍微伸直"}

    # 手肘過直
    if angle > ELBOW_MAX:
        return {"status": "incorrect", "message": "手肘過直，請保持自然微彎"}

    # 符合設定的範圍
    return {"status": "correct", "message": "手肘角度符合設定"}


def angle_3d(a, b, c):
    """使用三個 3D 座標計算角度，沿用原本演算法。"""

    v1 = [a[k] - b[k] for k in ("x", "y", "z")]
    v2 = [c[k] - b[k] for k in ("x", "y", "z")]

    n1 = math.sqrt(sum(x * x for x in v1))
    n2 = math.sqrt(sum(x * x for x in v2))

    if n1 < 1e-8 or n2 < 1e-8:
        return None

    cosine = sum(x * y for x, y in zip(v1, v2)) / (n1 * n2)
    cosine = max(-1.0, min(1.0, cosine))

    return round(math.degrees(math.acos(cosine)), 2)


def convert_pose_frame_to_3d(pose_frame):
    """
    將組員 PoseDetector 的結果轉換為 3D API 影格格式。

    無法取得完整有效資料時回傳 None。
    """

    if not pose_frame.get("detected"):
        return None

    world = pose_frame.get("world_landmarks") or {}
    image = pose_frame.get("landmarks") or {}

    required_world = (11, 12, 13, 14, 15, 16, 23, 24)
    required_image = (11, 12, 13, 14, 15, 16)

    if any(i not in world for i in required_world):
        return None

    if any(i not in image for i in required_image):
        return None

    try:
        for i in required_world:
            if any(not math.isfinite(float(world[i][k])) for k in ("x", "y", "z")):
                return None

        visibility = {}

        for side, indices in {
            "left": (11, 13, 15),
            "right": (12, 14, 16),
        }.items():
            for joint, index in zip(
                ("shoulder", "elbow", "wrist"),
                indices,
            ):
                value = float(image[index]["visibility"])

                if not math.isfinite(value):
                    return None

                if not 0 <= value <= 1:
                    return None

                visibility[f"{side}_{joint}_visibility"] = value

        angles = {
            "left_elbow": angle_3d(world[11], world[13], world[15]),
            "right_elbow": angle_3d(world[12], world[14], world[16]),
            "left_arm_raise": angle_3d(world[23], world[11], world[13]),
            "right_arm_raise": angle_3d(world[24], world[12], world[14]),
        }

        if any(value is None for value in angles.values()):
            return None

        time_seconds = float(pose_frame["timestamp"])

        if not math.isfinite(time_seconds) or time_seconds < 0:
            return None

    except (KeyError, TypeError, ValueError, OverflowError):
        return None

    return {
        "time_seconds": time_seconds,
        **angles,
        **visibility,
    }


def assess_arm_visibility(
    left_shoulder,
    left_elbow,
    left_wrist,
    right_shoulder,
    right_elbow,
    right_wrist,
    threshold=0.5,
):
    """
    評估左右手關鍵點的可見度。

    threshold=0.5 是暫定的追蹤警示門檻，
    不是動作正確與否的判斷標準。
    """

    left_visibility = min(left_shoulder, left_elbow, left_wrist)

    right_visibility = min(right_shoulder, right_elbow, right_wrist)

    return {
        "left_visibility": round(left_visibility, 4),
        "right_visibility": round(right_visibility, 4),
        "left_low_visibility": left_visibility < threshold,
        "right_low_visibility": right_visibility < threshold,
    }


SMOOTH_WINDOW = 7


UP_RATIO = 0.70


DOWN_RATIO = 0.30


MIN_AMPLITUDE = 20.0


MIN_REP_SECONDS = 0.20


def percentile(values, fraction):
    """以線性插值計算百分位數。"""
    ordered = sorted(values)

    if not ordered:
        raise ValueError("沒有角度資料")

    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)

    weight = position - lower

    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def smooth(values, window=SMOOTH_WINDOW):
    """使用移動中位數降低角度跳動。"""
    half = window // 2
    result = []

    for i in range(len(values)):
        start = max(0, i - half)
        end = min(len(values), i + half + 1)

        result.append(statistics.median(values[start:end]))

    return result


def count_reps(data, *, attempt_rise=None):
    """使用個人化幅度與遲滯門檻計次，可指定從起始位置抬起的最小幅度。"""
    if len(data) < SMOOTH_WINDOW:
        return [], None

    times = [row[0] for row in data]

    left = smooth([row[1] for row in data])
    right = smooth([row[2] for row in data])

    # 先使用左右手平均角度作為計次訊號
    signal = [(l + r) / 2 for l, r in zip(left, right)]

    # 以影片內百分位數暫時估計上下位置
    baseline = percentile(signal, 0.15)
    peak_level = percentile(signal, 0.90) if attempt_rise is None else max(signal)

    amplitude = peak_level - baseline

    if amplitude < (MIN_AMPLITUDE if attempt_rise is None else attempt_rise):
        return [], {
            "baseline": baseline,
            "peak_level": peak_level,
            "amplitude": amplitude,
            "status": "insufficient_amplitude",
        }

    up_threshold = baseline + amplitude * UP_RATIO
    down_threshold = baseline + amplitude * DOWN_RATIO

    if attempt_rise is not None:
        up_threshold = baseline + attempt_rise
        down_threshold = min(down_threshold, baseline + attempt_rise / 2)

    state = "waiting_down"
    start_time = None
    peak_time = None
    peak_angle = None

    reps = []

    for i, value in enumerate(signal):
        t = times[i]

        if state == "waiting_down":
            if value <= down_threshold:
                state = "ready"

        elif state == "ready":
            if value >= up_threshold:
                state = "up"
                start_time = t
                peak_time = t
                peak_angle = value

        elif state == "up":
            if value > peak_angle:
                peak_angle = value
                peak_time = t

            if value <= down_threshold:
                duration = t - start_time

                if duration >= MIN_REP_SECONDS:
                    reps.append(
                        {
                            "start": start_time,
                            "peak": peak_time,
                            "end": t,
                            "duration": duration,
                            "peak_angle": peak_angle,
                        }
                    )

                state = "ready"

    return reps, {
        "baseline": baseline,
        "peak_level": peak_level,
        "amplitude": amplitude,
        "up_threshold": up_threshold,
        "down_threshold": down_threshold,
        "status": "ok",
    }


def measure_recorded_pose(pose_frame):
    row = convert_pose_frame_to_3d(pose_frame)
    if row is None or any(
        row[f"{side}_{joint}_visibility"] < MIN_VISIBILITY
        for side in ("left", "right")
        for joint in ("shoulder", "elbow")
    ):
        return None

    world = pose_frame["world_landmarks"]
    shoulder_axis = tuple(world[11][axis] - world[12][axis] for axis in "xyz")
    shoulder_width = sqrt(sum(value * value for value in shoulder_axis))
    if shoulder_width < 1e-8:
        return None

    for side, shoulder, elbow, direction in (
        ("left", 11, 13, 1),
        ("right", 12, 14, -1),
    ):
        origin = [world[shoulder][axis] for axis in "xyz"]
        endpoint = [world[elbow][axis] for axis in "xyz"]
        projection = sum(
            (b - a) * axis for a, b, axis in zip(origin, endpoint, shoulder_axis)
        )
        outward = direction * projection / (shoulder_width * dist(origin, endpoint))
        row[f"{side}_lift"] = degrees(asin(max(0, min(1, outward))))
    return row


def score_recording(rows, *, target_lift=TARGET_LIFT):
    """Segment using the branch's 3D rep counter and score the common peak."""
    data = [(row["time_seconds"], row["left_lift"], row["right_lift"]) for row in rows]
    segments, _ = count_reps(data, attempt_rise=ATTEMPT_RISE)
    times = [item[0] for item in data]
    lifts = {
        side: smooth([row[f"{side}_lift"] for row in rows])
        for side in ("left", "right")
    }

    reps = []
    for number, segment in enumerate(segments, start=1):
        start = bisect_left(times, segment["start"])
        peak = bisect_left(times, segment["peak"])
        end = bisect_left(times, segment["end"])
        tracking_lost = any(
            times[i + 1] - times[i] > MAX_TRACKING_GAP_SECONDS
            for i in range(start, end)
        )
        row = rows[peak]
        quality = assess_arm_visibility(
            *(
                row[f"{side}_{joint}_visibility"]
                for side in ("left", "right")
                for joint in ("shoulder", "elbow", "wrist")
            ),
            threshold=MIN_VISIBILITY,
        )
        sides = {}
        for side in ("left", "right"):
            lift = round(lifts[side][peak], 2)
            elbow = (
                None
                if quality[f"{side}_low_visibility"]
                else round(row[f"{side}_elbow"], 2)
            )
            sides[side] = {
                "lift": lift,
                "elbow": elbow,
                "lift_passed": None if tracking_lost else lift >= target_lift,
                "elbow_passed": None
                if tracking_lost or elbow is None
                else check_elbow_angle(elbow)["status"] == "correct",
            }

        unreadable = tracking_lost or any(
            side["elbow"] is None for side in sides.values()
        )
        passed = all(
            side["lift_passed"] and side["elbow_passed"] for side in sides.values()
        )
        reps.append(
            {
                "rep": number,
                **segment,
                **sides,
                "status": "unreadable"
                if unreadable
                else "correct"
                if passed
                else "incorrect",
                "tracking_lost": tracking_lost,
            }
        )

    passed = sum(rep["status"] == "correct" for rep in reps)
    unreadable = sum(rep["status"] == "unreadable" for rep in reps)
    scored = len(reps) - unreadable
    return {
        "total_reps": len(reps),
        "scored_reps": scored,
        "passed_reps": passed,
        "failed_reps": scored - passed,
        "unreadable_reps": unreadable,
        "pass_rate": round(100 * passed / scored, 1) if scored else None,
        "target_lift": target_lift,
        "reps": reps,
    }


MAX_DURATION_MS = (
    30_000 if os.getenv("RENDER") == "true" else 120_000
)


def analyze_recording(path):
    """Use the same standing profile as live sessions and the CLI."""
    from backend.training import recording
    result = recording(path)
    result.pop("samples")
    return result
