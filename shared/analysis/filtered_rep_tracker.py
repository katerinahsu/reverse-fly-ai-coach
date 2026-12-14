
from analysis.error_filter import ErrorFilter
from analysis.rep_error_tracker import RepErrorTracker


class FilteredRepTracker:
    """整合影格錯誤過濾與單次動作錯誤追蹤。"""

    def __init__(self, min_consecutive_frames=3):
        self.error_filter = ErrorFilter(min_consecutive_frames)
        self.rep_tracker = RepErrorTracker()

    def update(self, error_type):
        """接收一個有效影格的錯誤判斷結果。"""

        self.error_filter.update(error_type)

        # 只將已確認的錯誤加入單次動作追蹤
        for error in self.error_filter.get_confirmed_errors():
            self.rep_tracker.add_frame_error(error)

    def finish_rep(self):
        """結束一次動作並重設影格過濾器。"""

        # 將本次動作的判定結果取出
        result = self.rep_tracker.finish_rep()

        # 下一次動作重新計算連續影格
        self.error_filter.reset()

        return result

    @property
    def total_reps(self):
        return self.rep_tracker.total_reps

    @property
    def incorrect_reps(self):
        return self.rep_tracker.incorrect_reps

