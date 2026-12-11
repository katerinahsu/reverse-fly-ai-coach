# 反向飛鳥 AI 教練｜網頁版

- `frontend/web_app.py` 啟動網頁，HTML、CSS、JavaScript 在同一目錄。
- `backend/api.py` 管理即時攝影與影片上傳 API。`backend/analysis.py` 負責逐下計次、手肘角度、幅度和整組合格率。
- `opencv_mediapipe/vision.py` 讀取影像和辨識骨架。`opencv_mediapipe/tracking.py` 處理即時追蹤品質與校正。

## 啟動

在解壓後這個版本的目錄內，用 Python 3.12 執行：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r frontend/requirements.txt -r opencv_mediapipe/requirements.txt
.venv/bin/python -m frontend.web_app
```

開啟 [錄影分析](http://127.0.0.1:8000/video)。測試期間請保留終端機。Windows 的 Python 路徑為 `.venv\Scripts\python.exe`。

本版保留 Flask 網頁的錄影分析與即時攝影流程。獨立的 FastAPI、SQLite 與歷史紀錄開發程式請參考原始專案。
