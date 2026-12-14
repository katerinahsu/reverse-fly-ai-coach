
from analysis.side_view_rep_counter import SideViewRepCounter
from analysis.side_view_rep_evaluator import SideViewRepEvaluator
from analysis.arm_analyzer import analyze_arms


class SideViewWorkoutAnalyzer:
    """整合側面拍攝的自動計次與動作品質評估。"""

    def __init__(self):
        self.counter = SideViewRepCounter()
        self.evaluator = SideViewRepEvaluator()

    def update(self, landmarks):
        """
        接收一個影格的 MediaPipe 關鍵點。

        只有完成一次完整動作時，
        才會輸出 rep_result。
        """

        # 1. 更新動作進度與完成次數
        counter_result = self.counter.update(landmarks)

        # 2. 判斷主要分析側的手肘姿勢
        arm_results = analyze_arms(landmarks)
        active_side = counter_result["side"]

        if active_side is None:
            arm_result = None
        elif counter_result["progress"] is None:
            arm_result = None
        else:
            arm_result = arm_results[active_side]

        # 3. 累積動作週期內的影格品質
        self.evaluator.update(arm_result)
        if counter_result["tracking_interrupted"]:
            self.evaluator.error_filter.reset()
            self.evaluator.total_frames = 0
            self.evaluator.valid_frames = 0

        # 4. 完成動作時產生最終評估
        rep_result = None

        if counter_result["completed_rep"]:
            rep_result = self.evaluator.finish_rep()

        return {
            "side": active_side,
            "progress": counter_result["progress"],
            "count": counter_result["count"],
            "completed_rep": counter_result["completed_rep"],
            "tracking_interrupted": counter_result["tracking_interrupted"],
            "rep_result": rep_result
        }

    def reset(self):
        """重新開始訓練時，重設計次與評估。"""
        self.counter.reset()
        self.evaluator = SideViewRepEvaluator()
