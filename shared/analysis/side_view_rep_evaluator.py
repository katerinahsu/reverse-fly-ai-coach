from thresholds import ELBOW_MIN, ELBOW_MAX

from analysis.error_filter import ErrorFilter


class SideViewRepEvaluator:
    """評估側面拍攝時，主要分析側的單次動作品質。"""

    def __init__(
        self,
        min_consecutive_frames=3,
        min_valid_ratio=0.7
    ):
        self.error_filter = ErrorFilter(
            min_consecutive_frames
        )

        self.min_valid_ratio = min_valid_ratio
        self.total_frames = 0
        self.valid_frames = 0
        self.rep_number = 0

    def update(self, arm_result):
        """接收主要分析側的一個影格結果。"""

        self.total_frames += 1

        if arm_result is None:
            self.error_filter.update(None)
            return

        status = arm_result["status"]

        if status == "unreadable":
            self.error_filter.update(None)
            return

        self.valid_frames += 1

        if status == "incorrect":
            angle = arm_result["angle"]

            if angle < ELBOW_MIN:
                error_type = "elbow_too_bent"
            elif angle > ELBOW_MAX:
                error_type = "elbow_too_straight"
            else:
                error_type = None

            self.error_filter.update(error_type)
        else:
            self.error_filter.update(None)

    def finish_rep(self):
        """完成一個動作週期並輸出判定結果。"""

        self.rep_number += 1

        valid_ratio = (
            self.valid_frames / self.total_frames
            if self.total_frames > 0 else 0.0
        )

        errors = self.error_filter.get_confirmed_errors()

        if valid_ratio < self.min_valid_ratio:
            status = "unreadable"
            errors = []
        elif errors:
            status = "incorrect"
        else:
            status = "correct"

        result = {
            "rep_number": self.rep_number,
            "status": status,
            "errors": errors,
            "valid_ratio": round(valid_ratio, 2)
        }

        # 準備下一次動作
        self.error_filter.reset()
        self.total_frames = 0
        self.valid_frames = 0

        return result
