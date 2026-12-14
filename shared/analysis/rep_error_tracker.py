
class RepErrorTracker:
    """追蹤每一次動作中出現的錯誤類型。"""

    def __init__(self):
        self.current_errors = set()
        self.total_reps = 0
        self.incorrect_reps = 0

    def add_frame_error(self, error_type):
        """記錄目前動作中某影格出現的錯誤。"""

        if error_type:
            self.current_errors.add(error_type)

    def finish_rep(self):
        """動作完成時，統計這一次的結果。"""

        errors = sorted(self.current_errors)
        is_correct = len(errors) == 0

        self.total_reps += 1

        if not is_correct:
            self.incorrect_reps += 1

        # 清空錯誤，準備追蹤下一次動作
        self.current_errors.clear()

        return {
            "rep_number": self.total_reps,
            "is_correct": is_correct,
            "errors": errors
        }
