
from analysis.filtered_rep_tracker import FilteredRepTracker
from analysis.rep_quality import RepQualityTracker


class RepEvaluator:
    """結合動作錯誤偵測與骨架資料品質判斷。"""

    def __init__(
        self,
        min_consecutive_frames=3,
        min_valid_ratio=0.7
    ):
        self.error_tracker = FilteredRepTracker(
            min_consecutive_frames
        )

        self.quality_tracker = RepQualityTracker(
            min_valid_ratio
        )

    def update(self, is_valid, error_type=None):
        """接收一個影格的品質與錯誤判斷。"""

        # 先記錄影格是否有效
        self.quality_tracker.update(is_valid)

        if is_valid:
            # 有效影格才進行錯誤追蹤
            self.error_tracker.update(error_type)
        else:
            # 無效影格中斷連續錯誤判定
            self.error_tracker.error_filter.update(None)

    def finish_rep(self):
        """結束一次動作，輸出最終判定。"""

        quality = self.quality_tracker.finish_rep()
        error_result = self.error_tracker.finish_rep()

        if not quality["is_readable"]:
            status = "unreadable"
        elif error_result["is_correct"]:
            status = "correct"
        else:
            status = "incorrect"

        return {
            "rep_number": error_result["rep_number"],
            "status": status,
            "errors": (
                error_result["errors"]
                if status == "incorrect" else []
            ),
            "valid_ratio": quality["valid_ratio"]
        }

