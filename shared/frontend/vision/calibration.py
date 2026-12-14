import math

# ==============================
# 1. 校正參數（初始測試值）
# ==============================

# 暫時取消固定軀幹角度限制
MIN_TORSO_ANGLE = 0.0

# 起始姿勢維持時間
BASELINE_SECONDS = 1.0

# 起始角度最大容許變化
BASELINE_MAX_CHANGE = 12.0

# 暫時取消固定上臂朝下角度限制
MAX_START_ARM_DOWN_ANGLE = 180.0

# 試做時間上限
TRIAL_SECONDS = 12.0

# 最低抬舉角度變化
MIN_RAISE_CHANGE = 30.0

# 回到起始位置的容許誤差
RETURN_TOLERANCE = 15.0

# 最低有效影格比例
MIN_VALID_RATIO = 0.8

# 最大追蹤中斷時間
MAX_TRACKING_GAP = 0.5

# 校正失敗後重新開始時間
AUTO_RETRY_SECONDS = 3.0

# 抬舉達標確認時間
RAISE_HOLD_SECONDS = 0.2

# 回到起始位置確認時間
RETURN_HOLD_SECONDS = 0.35



# ==============================
# 2. 計算兩個向量的夾角
# ==============================

def angle_between(a, b):

    na = math.hypot(*a)

    nb = math.hypot(*b)

    if na < 1e-8 or nb < 1e-8:
        return None

    cosine = (
        sum(
            x * y
            for x, y in zip(a, b)
        ) / (na * nb)
    )

    cosine = max(
        -1.0,
        min(1.0, cosine)
    )

    return math.degrees(
        math.acos(cosine)
    )


# ==============================
# 3. 計算校正需要的角度
# ==============================

def get_start_and_motion_angles(pose_frame):

    q = pose_frame["quality"]

    side = q["locked_side"]

    if (
        not q["usable"]
        or side not in ("left", "right")
    ):

        return None, None, None


    # 選擇分析側
    if side == "left":

        indices = (11, 13, 23)

    else:

        indices = (12, 14, 24)


    # 取得三維關鍵點
    points = pose_frame["world_landmarks"]

    xyz = []

    for i in indices:

        p = points.get(i)

        if p is None:

            return None, None, None

        v = (
            p["x"],
            p["y"],
            p["z"]
        )

        if not all(
            math.isfinite(x)
            for x in v
        ):

            return None, None, None

        xyz.append(v)

    shoulder, elbow, hip = xyz


    # 肩膀指向手肘
    arm = tuple(
        elbow[i] - shoulder[i]
        for i in range(3)
    )


    # 肩膀指向髖部
    torso = tuple(
        hip[i] - shoulder[i]
        for i in range(3)
    )


    # 攝影機座標的向下方向
    down = (0, 1, 0)


    # 手臂相對軀幹的抬舉角度
    arm_angle = angle_between(
        torso,
        arm
    )


    # 軀幹相對向下方向的角度
    torso_angle = angle_between(
        torso,
        down
    )


    # 上臂相對向下方向的角度
    arm_down_angle = angle_between(
        arm,
        down
    )

    return (
        arm_angle,
        torso_angle,
        arm_down_angle
    )


# ==============================
# 保留原本角度計算介面
# ==============================

def get_angles(pose_frame):

    arm, torso, _ = (
        get_start_and_motion_angles(
            pose_frame
        )
    )

    return arm, torso


# ==============================
# 4. 動作校正模組
# ==============================

class MotionCalibration:

    def __init__(self):

        self.reset()


    # ==========================
    # 重設校正狀態
    # ==========================

    def reset(self):

        self.status = "WAIT_START"

        self.baseline = []

        self.start_time = None

        self.base_angle = None

        self.baseline_side = None

        self.trial_start = None

        self.peak = None

        self.total = 0

        self.valid = 0

        self.last_valid = None

        self.last_timestamp = None

        self.failure_reason = None

        self.failed_at = None

        self.raised_since = None

        self.raised_confirmed = False

        self.return_since = None

        self.message = (
            "Sit and lean forward, arms down"
        )


    # ==========================
    # 檢查是否需要重新校正
    # ==========================

    def retry_due(self, timestamp):

        return (
            self.status == "FAILED"
            and self.failed_at is not None
            and timestamp - self.failed_at
            >= AUTO_RETRY_SECONDS
        )


    # ==========================
    # 處理校正失敗
    # ==========================

    def fail(self, reason, timestamp):

        self.status = "FAILED"

        self.failure_reason = reason

        self.failed_at = timestamp

        self.message = reason

        print("====================")

        print("校正失敗原因：", reason)

        print(
            "3 秒後重新選擇分析側，"
            "請回到起始姿勢"
        )

        print("====================")


    # ==========================
    # 清除起始姿勢資料
    # ==========================

    def clear_baseline(self):

        self.baseline = []

        self.start_time = None

        self.baseline_side = None


    # ==========================
    # 更新校正流程
    # ==========================

    def update(self, pose_frame):

        t = pose_frame["timestamp"]

        side = pose_frame["quality"][
            "locked_side"
        ]

        arm, torso, arm_down = (
            get_start_and_motion_angles(
                pose_frame
            )
        )

        valid = all(
            v is not None
            for v in (
                arm,
                torso,
                arm_down
            )
        )

        gap = (
            self.last_timestamp is not None
            and t - self.last_timestamp
            > MAX_TRACKING_GAP
        )

        self.last_timestamp = t


        # ======================
        # 階段一：失敗後等待重試
        # ======================

        if self.status == "FAILED":

            remaining = max(
                0,
                AUTO_RETRY_SECONDS
                - (t - self.failed_at)
            )

            self.message = (
                f"Retry in "
                f"{math.ceil(remaining)}s"
                f" - arms down"
            )


        # ======================
        # 階段二：確認起始姿勢
        # ======================

        elif self.status == "WAIT_START":


            # 關鍵點無法判讀
            if not valid:

                self.clear_baseline()

                self.message = (
                    "Adjust camera - tracking unavailable"
                )


            # 軀幹前傾不足
            elif torso < MIN_TORSO_ANGLE:

                self.clear_baseline()

                self.message = (
                    f"Lean forward - torso "
                    f"{torso:.1f} deg"
                )


            # 上臂尚未放下
            elif (
                arm_down
                > MAX_START_ARM_DOWN_ANGLE
            ):

                self.clear_baseline()

                self.message = (
                    "Lower upper arm - starting position"
                )


            else:

                # 分析側改變或追蹤中斷
                # 重新記錄起始角度
                if (
                    gap
                    or side != self.baseline_side
                    or not self.baseline
                ):

                    self.baseline = [arm]

                    self.start_time = t

                    self.baseline_side = side

                else:

                    self.baseline.append(arm)


                # 起始姿勢變化過大
                if (
                    max(self.baseline)
                    - min(self.baseline)
                    > BASELINE_MAX_CHANGE
                ):

                    self.baseline = [arm]

                    self.start_time = t


                self.message = (
                    "Hold starting position - arms down"
                )


                # 起始姿勢確認完成
                if (
                    t - self.start_time
                    >= BASELINE_SECONDS
                ):

                    self.base_angle = (
                        sum(self.baseline)
                        / len(self.baseline)
                    )

                    self.peak = self.base_angle

                    self.trial_start = t

                    self.last_valid = t

                    self.status = "TRIAL"

                    self.message = (
                        f"Raise and lower once "
                        f"({TRIAL_SECONDS:.0f}s)"
                    )

                    print("====================")

                    print(
                        "起始姿勢確認完成"
                    )

                    print(
                        f"固定分析側：{side}"
                    )

                    print(
                        f"起始手臂角度："
                        f"{self.base_angle:.1f} deg"
                    )

                    print(
                        "請開始試做俯身飛鳥"
                    )

                    print("====================")


        # ======================
        # 階段三：試做動作
        # ======================

        elif self.status == "TRIAL":


            # 試做期間禁止切換分析側
            if side != self.baseline_side:

                self.fail(
                    "Tracking side changed",
                    t
                )


            # 追蹤中斷過久
            elif (
                gap
                or t - self.last_valid
                > MAX_TRACKING_GAP
            ):

                self.fail(
                    "Tracking lost for too long",
                    t
                )


            else:

                self.total += 1


                # 有效影格
                if valid:

                    self.valid += 1

                    self.last_valid = t

                    self.peak = max(
                        self.peak,
                        arm
                    )


                    # ==================
                    # 確認抬舉動作
                    # ==================

                    if (
                        arm - self.base_angle
                        >= MIN_RAISE_CHANGE
                    ):

                        if self.raised_since is None:

                            self.raised_since = t

                        if (
                            t - self.raised_since
                            >= RAISE_HOLD_SECONDS
                        ):

                            self.raised_confirmed = True

                    else:

                        self.raised_since = None


                    # ==================
                    # 確認下放動作
                    # ==================

                                        # 確認手臂回到起始角度
                    if (
                        self.raised_confirmed
                        and abs(
                            arm - self.base_angle
                        ) <= RETURN_TOLERANCE
                    ):

                        if self.return_since is None:
                            self.return_since = t

                    else:
                        self.return_since = None


                # 無效影格
                else:

                    self.raised_since = None

                    self.return_since = None


                # ==================
                # 計算有效影格比例
                # ==================

                ratio = (
                    self.valid / self.total
                )


                # 是否完成下放
                returned = (
                    valid

                    and self.return_since is not None

                    and t - self.return_since
                    >= RETURN_HOLD_SECONDS
                )


                # 剩餘試做時間
                remaining = max(
                    0,

                    TRIAL_SECONDS
                    - (t - self.trial_start)
                )


                # 更新即時操作提示
                action = (
                    "Lower and hold"
                    if self.raised_confirmed
                    else "Raise arms"
                )

                self.message = (
                    f"{action} "
                    f"({math.ceil(remaining)}s)"
                )


                # ==================
                # 校正成功
                # ==================

                if (
                    self.raised_confirmed

                    and returned

                    and ratio >= MIN_VALID_RATIO
                ):

                    self.status = "PASSED"

                    self.message = (
                        "Trial passed - ready for training"
                    )

                    print("====================")

                    print("校正成功！")

                    print(
                        f"起始角度："
                        f"{self.base_angle:.1f} deg"
                    )

                    print(
                        f"最高角度："
                        f"{self.peak:.1f} deg"
                    )

                    print(
                        f"角度變化："
                        f"{self.peak - self.base_angle:.1f} deg"
                    )

                    print(
                        f"有效影格比例："
                        f"{ratio:.1%}"
                    )

                    print("可以開始正式訓練")

                    print("====================")


                # ==================
                # 超過試做時間
                # ==================

                elif remaining <= 0:

                    reasons = []


                    # 有效影格不足
                    if ratio < MIN_VALID_RATIO:

                        reasons.append(
                            f"Valid ratio too low: "
                            f"{ratio:.1%}"
                        )


                    # 抬舉幅度不足
                    if not self.raised_confirmed:

                        change = (
                            self.peak - self.base_angle
                        )

                        if change < MIN_RAISE_CHANGE:

                            reasons.append(
                                f"Raise change too small: "
                                f"{change:.1f} deg"
                            )

                        else:

                            reasons.append(
                                "Raise not sustained"
                            )


                    # 未確認下放
                    if not returned:

                        reasons.append(
                            "Did not confirm return "
                            "to starting position"
                        )


                    self.fail(
                        " | ".join(reasons),
                        t
                    )


        # ======================
        # 階段四：回傳校正結果
        # ======================

        raise_range = (
            self.peak - self.base_angle
            if self.peak is not None
            else None
        )

        valid_ratio = (
            self.valid / self.total
            if self.total
            else None
        )

        return {

            "status": self.status,

            "passed": self.status == "PASSED",

            "message": self.message,

            "arm_raise_angle": arm,

            "torso_angle": torso,

            "raise_range": raise_range,

            "baseline_angle": self.base_angle,

            "peak_angle": self.peak,

            "valid_ratio": valid_ratio,

            "failure_reason": self.failure_reason,

            "arm_down_angle": arm_down

        }
