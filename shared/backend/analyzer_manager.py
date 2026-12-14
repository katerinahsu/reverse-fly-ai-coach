
import threading

from copy import deepcopy
from backend.rep_result_saver import save_completed_rep

from analysis.side_view_workout_analyzer import (
    SideViewWorkoutAnalyzer
)


class AnalyzerManager:
    """
    管理每位使用者、每次訓練的動作分析狀態。

    同一使用者的不同訓練使用不同分析器，
    不同使用者也不會共用計數狀態。
    """

        
    def __init__(self):
        self._analyzers = {}

        # 記錄每次訓練最後成功處理的影格編號
        self._last_frame_ids = {}

        self._lock = threading.RLock()

    def start(self, user_id, session_id):
        """建立新的分析器。"""

        key = (user_id, session_id)

        with self._lock:
            if key in self._analyzers:
                raise ValueError("這次訓練已經開始分析")

            self._analyzers[key] = SideViewWorkoutAnalyzer()
            self._last_frame_ids[key] = -1

    def update(self, user_id, session_id, landmarks):
        """分析一個影格，並更新該次訓練的計數。"""

        key = (user_id, session_id)

        with self._lock:
            analyzer = self._analyzers.get(key)

            if analyzer is None:
                raise LookupError("找不到進行中的分析訓練")

            return analyzer.update(landmarks)
    
    def update_and_save(
        self,
        user_id,
        session_id,
        landmarks,
        frame_id=None
    ):
        """
        分析影格並自動儲存完成的動作。

        frame_id 用來拒絕重複或過期影格。
        寫入失敗時恢復分析器狀態。
        """

        key = (user_id, session_id)

        with self._lock:
            analyzer = self._analyzers.get(key)

            if analyzer is None:
                raise LookupError(
                    "找不到進行中的分析訓練"
                )

            # 驗證影格編號
            if frame_id is not None:
                if type(frame_id) is not int or frame_id < 0:
                    raise ValueError(
                        "frame_id 必須是非負整數"
                    )

                last_id = self._last_frame_ids[key]

                if frame_id <= last_id:
                    raise ValueError(
                        "影格重複或順序過期"
                    )

            # 備份影格分析前的狀態
            previous_analyzer = deepcopy(analyzer)

            try:
                result = analyzer.update(landmarks)

                rep_id = save_completed_rep(
                    user_id=user_id,
                    session_id=session_id,
                    analysis_result=result
                )

                # 分析和儲存都成功，才更新影格序號
                if frame_id is not None:
                    self._last_frame_ids[key] = frame_id

                return {
                    **result,
                    "saved_rep_id": rep_id
                }

            except Exception:
                self._analyzers[key] = previous_analyzer
                raise



    def stop(self, user_id, session_id):
        """結束該次訓練並清除分析狀態。"""

        key = (user_id, session_id)

        with self._lock:
            if key not in self._analyzers:
                raise LookupError("找不到進行中的分析訓練")

            del self._analyzers[key]
            self._last_frame_ids.pop(key, None)


analyzer_manager = AnalyzerManager()
