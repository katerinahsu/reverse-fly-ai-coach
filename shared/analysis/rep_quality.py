
class RepQualityTracker:
    """追蹤單次動作的骨架資料是否足夠判讀。"""

    def __init__(self, min_valid_ratio=0.7):
        if not 0 < min_valid_ratio <= 1:
            raise ValueError("有效影格比例門檻必須介於 0 到 1 之間")

        self.min_valid_ratio = min_valid_ratio
        self.total_frames = 0
        self.valid_frames = 0

    def update(self, is_valid):
        """記錄一個影格是否具有有效骨架資料。"""

        if not isinstance(is_valid, bool):
            raise ValueError("is_valid 必須是 True 或 False")

        self.total_frames += 1

        if is_valid:
            self.valid_frames += 1

    def finish_rep(self):
        """計算有效影格比例，判斷是否可以分析。"""

        valid_ratio = (
            self.valid_frames / self.total_frames
            if self.total_frames > 0 else 0.0
        )

        is_readable = (
            self.total_frames > 0
            and valid_ratio >= self.min_valid_ratio
        )

        result = {
            "total_frames": self.total_frames,
            "valid_frames": self.valid_frames,
            "valid_ratio": round(valid_ratio, 2),
            "is_readable": is_readable
        }

        # 清空計數，準備下一次動作
        self.total_frames = 0
        self.valid_frames = 0

        return result

