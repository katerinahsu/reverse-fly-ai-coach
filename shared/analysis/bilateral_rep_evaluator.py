
from analysis.arm_error_filter import ArmErrorFilter
from analysis.rep_quality import RepQualityTracker


class BilateralRepEvaluator:
    """整合左右手錯誤過濾與單次動作可判讀程度。"""

    def __init__(
        self,
        min_consecutive_frames=3,
        min_valid_ratio=0.7
    ):
        self.error_filter = ArmErrorFilter(
            min_consecutive_frames
        )
        self.quality_tracker = RepQualityTracker(
            min_valid_ratio
        )
        self.rep_number = 0

    def update(self, arm_results):
        """接收單一影格的左右手分析結果。"""

        is_valid = all(
            arm_results[side]["status"] != "unreadable"
            for side in ("left", "right")
        )

        self.quality_tracker.update(is_valid)

        if is_valid:
            self.error_filter.update(arm_results)
        else:
            # 遮擋時中斷連續計數
            self.error_filter.update({
                side: {
                    "angle": arm_results[side].get("angle"),
                    "status": "unreadable"
                }
                for side in ("left", "right")
            })

    def finish_rep(self):
        """動作週期結束後，輸出單次動作評估結果。"""

        quality = self.quality_tracker.finish_rep()
        errors = self.error_filter.get_confirmed_errors()

        self.rep_number += 1

        if not quality["is_readable"]:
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
            "valid_ratio": quality["valid_ratio"]
        }

        self.error_filter.reset()
        return result
