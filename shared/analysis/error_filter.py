
class ErrorFilter:
    """過濾短暫的影格錯誤，避免單一影格誤判。"""

    def __init__(self, min_consecutive_frames=3):
        if min_consecutive_frames < 1:
            raise ValueError("連續影格門檻至少為 1")

        self.min_frames = min_consecutive_frames
        self.consecutive_counts = {}
        self.confirmed_errors = set()

    def update(self, error_type):
        """接收一個影格的錯誤類型。None 代表有效且無錯誤。"""

        # 每個影格最多傳入一種錯誤
        if error_type is None:
            self.consecutive_counts.clear()
            return

        count = self.consecutive_counts.get(error_type, 0) + 1

        # 只保留目前這一種類型的連續計數
        self.consecutive_counts = {error_type: count}

        if count >= self.min_frames:
            self.confirmed_errors.add(error_type)

    def get_confirmed_errors(self):
        """取得已確認的錯誤類型。"""
        return sorted(self.confirmed_errors)

    def reset(self):
        """開始下一次動作時重設狀態。"""
        self.consecutive_counts.clear()
        self.confirmed_errors.clear()
