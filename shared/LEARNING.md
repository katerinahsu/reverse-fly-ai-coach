# 從一支影片讀懂反向飛鳥 AI 教練

先從「上傳影片」跑一次，保持「儲存至訓練紀錄」未勾選。打開瀏覽器開發者工具的 Network，找到 analyze-video。觀察回應中的 saved、session_id、reps 和 preview_motion，再沿下面的順序讀程式。

| 位置 | 負責的工作 | 可以練習的技能 |
|---|---|---|
| 各版本的 frontend/web_app.py | 找到共用資料夾，啟動網站 | Python 模組、路徑與環境變數 |
| shared/frontend/templates/video.html、static/js/video.js | 選檔、送出影片、顯示結果 | HTML 表單、非同步請求、JSON |
| shared/integration_app.py | 檢查登入、解析儲存選項、轉交分析 | FastAPI、Flask、HTTP 狀態碼 |
| 各版本的 opencv_mediapipe/vision.py | 解碼影格，取得骨架與時間 | OpenCV、MediaPipe、座標與可信度 |
| 各版本的 backend/analysis.py | 計算關節角度，找出一次動作的起點和頂點 | 向量、三角函數、動作計數 |
| shared/backend/training.py | 統一處理錄影與即時訓練資料 | 狀態管理、時間序列 |
| shared/thresholds.csv、backend/quality.py | 讀取門檻、逐下分級、判斷軀幹代償 | 規則設計、百分位數、持續時間 |
| shared/backend/features.py | 計算統計量、角速度與小波功率 | NumPy、訊號處理、缺值處理 |
| shared/backend/replay.py | 以關節座標產生實測與參考軌跡 | 插值、身體比例、座標轉換 |
| shared/frontend/static/js/motion.js | 同步原片、繪製人偶、計算鏡頭範圍 | Three.js、正交投影、瀏覽器事件 |
| shared/backend/reports.py、shared/database/ | 按會員保存及查詢訓練 | SQLite、交易、資料隔離 |
| shared/tests/ | 驗證預覽、儲存、計分及回放 | pytest、回歸測試 |

## 為什麼角度不同也能同分？

測試片第 1 下左上臂約 59.20°，第 3 下約 60.06°，都落在不合格區間。四下的左肘、右肘、左上臂、右上臂依序都是有疑慮、可以、不合格、有疑慮。依 quality.py 的 REP_POINTS，手臂分數為 (60 + 85 + 0 + 60) ÷ 4 = 51.25。軀幹偏移另行判定，可能影響分級，不會直接改寫這個手臂分數。

## 三個可以自己驗證的練習

1. 在測試副本中比較未勾選和勾選儲存的 API 回應，說明為什麼兩者都能回放，只有後者有歷史編號。
2. 找到 motion.js 的 frameClip，切換正面與側面。觀察程式如何用整下一起取景，避免每幀縮放。
3. 讀 shared/tests/test_preview_replay.py，找出驗證資料庫沒有新增紀錄的斷言。再讀 test_replay.py，確認參考人偶的手臂長度是否保持一致。

## 專題口試

可以用「骨架辨識、動作判斷、視覺回饋」三步介紹。MediaPipe 提供預訓練的姿態估計模型，團隊撰寫計數、分級和回放程式。影片的合格率描述動作達到規則的比例。若要宣稱系統的辨識準確率，還需要人工標註並逐下比對。
