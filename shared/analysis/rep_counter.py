
# analysis/rep_counter.py

class RepCounter:
    def __init__(self):
        self.count = 0
        self.state = "down"

        # 暫定門檻：0 = 下垂，1 = 抬舉頂點
        self.up_threshold = 0.8
        self.down_threshold = 0.2

    def update(self, progress):
        """
        progress：動作抬舉進度，範圍 0～1
        回傳：目前完成的動作次數

        注意：目前只使用模擬資料測試，
        尚未接上 MediaPipe。
        """

        if progress is None:
            return self.count

        # 避免無效資料
        if not 0 <= progress <= 1:
            return self.count

        # 從下垂位置抬起
        if self.state == "down":
            if progress >= self.up_threshold:
                self.state = "up"

        # 從頂點回到下垂位置
        elif self.state == "up":
            if progress <= self.down_threshold:
                self.count += 1
                self.state = "down"

        return self.count
