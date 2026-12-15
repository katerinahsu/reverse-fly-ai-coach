"""Measure and score one set of bilateral reverse flys from pose landmarks."""

from dataclasses import dataclass

import numpy as np

from analysis.action_checker import check_elbow_angle
from thresholds import TARGET_LIFT, MIN_VISIBILITY, MAX_TRACKING_GAP_SECONDS
from analysis.angles import calculate_angle
from analysis.rep_counter import RepCounter


@dataclass(frozen=True)
class FramePose:
    lift: tuple[float, float]
    elbow: tuple[float | None, float | None]


@dataclass(frozen=True)
class RepResult:
    start_ms: int
    end_ms: int
    lift: tuple[float, float]
    elbow: tuple[float | None, float | None]
    status: str
    messages: tuple[str, ...]


def measure_pose(landmarks, min_visibility=MIN_VISIBILITY):
    """Measure outward upper-arm lift and elbow angles in world coordinates."""
    if len(landmarks) < 17:
        return None

    points = {}
    for index in range(11, 17):
        landmark = landmarks[index]
        coordinates = np.array([landmark.x, landmark.y, landmark.z], dtype=float)
        if landmark.visibility >= min_visibility and np.isfinite(coordinates).all():
            points[index] = coordinates
    if not all(index in points for index in (11, 12, 13, 14)):
        return None

    # Shoulder axis points from the person's right shoulder to their left.
    shoulder_axis = points[11] - points[12]
    shoulder_width = np.linalg.norm(shoulder_axis)
    if shoulder_width <= 1e-6:
        return None
    shoulder_axis /= shoulder_width

    lifts, elbows = [], []
    for shoulder, elbow, wrist, direction in ((11, 13, 15, 1), (12, 14, 16, -1)):
        upper_arm = points[elbow] - points[shoulder]
        arm_length = np.linalg.norm(upper_arm)
        if arm_length <= 1e-6:
            return None
        outward_fraction = direction * np.dot(upper_arm, shoulder_axis) / arm_length
        lifts.append(float(np.degrees(np.arcsin(np.clip(outward_fraction, 0, 1)))))
        elbows.append(
            calculate_angle(points[shoulder], points[elbow], points[wrist])
            if wrist in points else None
        )
    return FramePose(tuple(lifts), tuple(elbows))


class ReverseFlyAnalyzer:
    def __init__(self, target_lift=TARGET_LIFT, max_gap_ms=MAX_TRACKING_GAP_SECONDS*1000):
        # Count attempts from 25° even when they fall short of the quality target.
        self.counter = RepCounter(up_threshold=25 / 90, down_threshold=15 / 90)
        self.target_lift = target_lift
        self.max_gap_ms = max_gap_ms
        self.reps = []
        self._seen_bottom = False
        self._last_pose_ms = None
        self._start_ms = None
        self._tracking_lost = False
        self._peaks = []

    @property
    def pass_rate(self):
        scored = [rep for rep in self.reps if rep.status != "unreadable"]
        return sum(rep.status == "correct" for rep in scored) / len(scored) if scored else None

    def update(self, timestamp_ms, pose):
        """Return a result when a raised attempt returns to the bottom."""
        if pose is None:
            return None

        progress = max(pose.lift) / 90
        gap = (
            self._last_pose_ms is not None
            and timestamp_ms - self._last_pose_ms > self.max_gap_ms
        )
        self._last_pose_ms = timestamp_ms
        if gap:
            self._seen_bottom = False
            if self.counter.state == "up":
                self._tracking_lost = True

        if progress <= self.counter.down_threshold:
            self._seen_bottom = True
        if not self._seen_bottom and self.counter.state == "down":
            return None

        previous_state = self.counter.state
        self.counter.update(progress)
        if self.counter.state == "up":
            if previous_state == "down":
                self._start_ms = timestamp_ms
                self._tracking_lost = False
                self._peaks = list(zip(pose.lift, pose.elbow))
            for side, (lift, elbow) in enumerate(zip(pose.lift, pose.elbow)):
                peak_lift, peak_elbow = self._peaks[side]
                if lift > peak_lift or (lift == peak_lift and peak_elbow is None):
                    self._peaks[side] = (lift, elbow)
            return None
        if previous_state == "down":
            return None

        result = self._score(timestamp_ms)
        self.reps.append(result)
        return result

    def _score(self, timestamp_ms):
        lifts, elbows = zip(*self._peaks)
        elbow_checks = [check_elbow_angle(angle) for angle in elbows]
        sides = ("左側", "右側")
        messages = [
            f'{side}{check["message"]}'
            for side, check in zip(sides, elbow_checks)
            if check["status"] == "unreadable"
        ]
        if self._tracking_lost:
            messages.append("動作中骨架追蹤中斷")

        if messages:
            status = "unreadable"
        else:
            for side, lift, check in zip(sides, lifts, elbow_checks):
                if lift < self.target_lift:
                    messages.append(f"{side}幅度不足")
                if check["status"] == "incorrect":
                    messages.append(f'{side}{check["message"]}')
            status = "incorrect" if messages else "correct"
        return RepResult(
            self._start_ms, timestamp_ms, lifts, elbows, status, tuple(messages)
        )
