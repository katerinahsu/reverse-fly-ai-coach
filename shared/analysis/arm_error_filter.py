from thresholds import ELBOW_MIN, ELBOW_MAX

from analysis.error_filter import ErrorFilter


class ArmErrorFilter:
    """分別追蹤左右手的連續錯誤影格。"""

    def __init__(self, min_consecutive_frames=3):
        self.filters = {
            "left": ErrorFilter(min_consecutive_frames),
            "right": ErrorFilter(min_consecutive_frames),
        }

    def update(self, arm_results):
        """接收 analyze_arms() 的左右手判定結果。"""

        for side in ("left", "right"):
            result = arm_results[side]
            angle = result["angle"]
            status = result["status"]

            if status == "incorrect":
                if angle < ELBOW_MIN:
                    error_type = f"{side}_elbow_too_bent"
                elif angle > ELBOW_MAX:
                    error_type = f"{side}_elbow_too_straight"
                else:
                    error_type = None

                self.filters[side].update(error_type)

            elif status == "correct":
                self.filters[side].update(None)

            # unreadable 時不當作正確或錯誤，
            # 但要中斷連續計數，避免跨遮擋累積。
            else:
                self.filters[side].update(None)

    def get_confirmed_errors(self):
        """回傳左右手已確認的錯誤清單。"""

        errors = []

        for side in ("left", "right"):
            errors.extend(
                self.filters[side].get_confirmed_errors()
            )

        return sorted(errors)

    def reset(self):
        """下一次動作開始前，重設左右手狀態。"""

        for error_filter in self.filters.values():
            error_filter.reset()
