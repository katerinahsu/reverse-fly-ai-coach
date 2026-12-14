from analysis.rep_counter import RepCounter
from analysis.side_view_progress import calculate_side_progress


class SideViewRepCounter:
    """以側面姿態關鍵點計次，並避免追蹤中斷後誤計次。"""

    def __init__(self, min_visibility=0.5, max_missing_frames=3):
        if type(max_missing_frames) is not int or max_missing_frames < 1:
            raise ValueError("max_missing_frames 必須是至少 1 的整數")

        self.counter = RepCounter()
        self.min_visibility = min_visibility
        self.max_missing_frames = max_missing_frames
        self.active_side = None
        self.missing_frames = 0

    def update(self, landmarks):
        """輸入一個影格，回傳進度、累積次數及是否剛完成動作。"""
        result = calculate_side_progress(
            landmarks, min_visibility=self.min_visibility
        )
        detected_side = result["side"]
        progress = result["progress"]

        if self.active_side is None and detected_side is not None:
            self.active_side = detected_side

        # 僅使用原先選定的側別，不因畫面切換而混合不同側的進度。
        if detected_side != self.active_side:
            progress = None

        interrupted = False
        if progress is None:
            self.missing_frames += 1
            if self.missing_frames == self.max_missing_frames:
                # 取消尚未完成的半次動作，已完成的 count 不歸零。
                self.counter.state = "down"
                interrupted = True
        else:
            self.missing_frames = 0

        previous_count = self.counter.count
        self.counter.update(progress)

        return {
            "side": self.active_side,
            "progress": progress,
            "count": self.counter.count,
            "completed_rep": self.counter.count > previous_count,
            "tracking_interrupted": interrupted,
        }

    def reset(self):
        """開始全新訓練時，清除累積次數與追蹤狀態。"""
        self.counter = RepCounter()
        self.active_side = None
        self.missing_frames = 0
