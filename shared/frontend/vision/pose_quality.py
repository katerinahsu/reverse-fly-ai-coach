
import math
from config import MIN_VISIBILITY, REQUIRED_JOINTS


# ==============================
# 1. 檢查單一關鍵點
# ==============================

def is_valid_point(point):

    if point is None:
        return False

    x = point["x"]
    y = point["y"]
    visibility = point["visibility"]

    return (
        all(
            math.isfinite(v)
            for v in (x, y, visibility)
        )
        and visibility >= MIN_VISIBILITY
        and 0 <= x <= 1
        and 0 <= y <= 1
    )


# ==============================
# 2. 檢查左右側拍攝品質
# ==============================

def check_pose_quality(pose_frame):

    scores = {}

    if pose_frame["detected"]:

        points = pose_frame["landmarks"]

        for side, indices in REQUIRED_JOINTS.items():

            joints = [
                points.get(i)
                for i in indices
            ]

            if all(
                is_valid_point(p)
                for p in joints
            ):

                scores[side] = (
                    sum(
                        p["visibility"]
                        for p in joints
                    ) / len(joints)
                )

    selected = (
        max(scores, key=scores.get)
        if scores
        else None
    )

    if not pose_frame["detected"]:
        status = "NO_PERSON"

    elif selected:
        status = "READY"

    else:
        status = "LOW_QUALITY"

    messages = {
        "NO_PERSON": "No person detected",

        "LOW_QUALITY":
            "Adjust camera or body position",

        "READY":
            f"Ready - {selected} side"
    }

    return {
        "usable": bool(scores),
        "status": status,
        "selected_side": selected,
        "valid_sides": list(scores),
        "side_scores": scores,
        "message": messages[status]
    }


# ==============================
# 3. 分析側追蹤與鎖定
# ==============================

class PoseQualityTracker:

    def __init__(
        self,
        stable_seconds=1.0,
        switch_margin=0.10
    ):

        self.stable_seconds = stable_seconds

        self.switch_margin = switch_margin

        self.reset()


    # ==========================
    # 重設分析側
    # ==========================

    def reset(self):

        self.locked_side = None

        self.candidate_side = None

        self.candidate_since = None

        self.last_timestamp = None


    # ==========================
    # 更新品質判斷
    # ==========================

    def update(
        self,
        pose_frame,
        allow_reselect=False
    ):

        q = check_pose_quality(pose_frame)

        t = pose_frame["timestamp"]

        scores = q["side_scores"]

        best = q["selected_side"]

        gap = (
            self.last_timestamp is not None
            and t - self.last_timestamp > 0.5
        )

        self.last_timestamp = t


        # ======================
        # 校正前允許重新選側
        # ======================

        if (
            allow_reselect
            and self.locked_side is not None
        ):

            old = self.locked_side

            if (
                gap
                or old not in scores
                or (
                    best != old
                    and scores[best] - scores[old]
                    >= self.switch_margin
                )
            ):

                self.locked_side = None

                self.candidate_side = None

                self.candidate_since = None


        # ======================
        # 尚未選定分析側
        # ======================

        if self.locked_side is None:

            if not scores:

                self.candidate_side = None

                self.candidate_since = None

                q["locked_side"] = None

                return q

            candidate = self.candidate_side

            if (
                gap
                or candidate not in scores
                or (
                    best != candidate
                    and scores[best]
                    - scores[candidate]
                    >= self.switch_margin
                )
            ):

                self.candidate_side = best

                self.candidate_since = t


            # 確認候選側持續穩定
            if (
                t - self.candidate_since
                >= self.stable_seconds
            ):

                self.locked_side = (
                    self.candidate_side
                )

                print(
                    "已選定分析側：",
                    self.locked_side
                )

            else:

                q.update(
                    usable=False,

                    status="CALIBRATING",

                    selected_side=self.candidate_side,

                    locked_side=None,

                    message=(
                        "Keep position - selecting side"
                    )
                )

                return q


        # ======================
        # 已選定分析側
        # ======================

        side = self.locked_side

        q["locked_side"] = side

        q["selected_side"] = side


        # 未偵測到人體
        if not pose_frame["detected"]:

            q.update(
                usable=False,

                status="NO_PERSON",

                message="No person detected"
            )


        # 固定側無法判讀
        elif side not in scores:

            q.update(
                usable=False,

                status="LOW_QUALITY",

                message=(
                    f"Adjust camera - "
                    f"{side} not visible"
                )
            )


        # 固定側符合品質要求
        else:

            side_status = (
                "selected"
                if allow_reselect
                else "locked"
            )

            q.update(
                usable=True,

                status="READY",

                message=(
                    f"Ready - "
                    f"{side} {side_status}"
                )
            )

        return q
