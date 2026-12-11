[README .md](https://github.com/user-attachments/files/36198797/README.md)
# 反向飛鳥 AI 教練

上傳一組俯身反向飛鳥的錄影，網頁會逐下顯示左右手肘角度、左右上臂開合幅度與達標判定，並計算整組動作合格率。點擊結果表中的時間，可跳回影片的動作頂點。網頁也提供即時攝影與姿態校正。

## 開始使用

建議使用 Python 3.12。在專案根目錄執行以下指令。

**macOS／Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r frontend/requirements.txt -r opencv_mediapipe/requirements.txt
.venv/bin/python -m frontend.web_app
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r frontend/requirements.txt -r opencv_mediapipe/requirements.txt
.\.venv\Scripts\python.exe -m frontend.web_app
```

終端機顯示伺服器已啟動後，保持終端機運作，再開啟[錄影分析頁](http://127.0.0.1:8000/video)。如果瀏覽器顯示「拒絕連線」，先確認終端機中的服務仍在執行。

1. 選擇包含一組動作的影片，再按「開始分析」。
2. 查看逐下的左右角度、幅度判定和整組合格率。

支援 MP4、MOV、AVI、WebM，單檔上限為 100 MB、2 分鐘。請用固定機位拍攝單人，讓雙肩、手肘和手腕入鏡，並在影片開頭和結尾保留雙臂放下的畫面。

## 程式分工

| 目錄 | 職責 | 主要 Python 檔案 |
| --- | --- | --- |
| `frontend/` | 啟動 Flask 網頁，呈現影片上傳、預覽和分析結果。HTML、CSS、JavaScript 分別放在 `templates/` 和 `static/`。 | [web_app.py](frontend/web_app.py) |
| `backend/` | 接收上傳與即時影格，將骨架資料轉成逐下判定和整組結果。 | [api.py](backend/api.py)、[analysis.py](backend/analysis.py) |
| `opencv_mediapipe/` | OpenCV 讀取影片和時間戳，MediaPipe 擷取 2D／3D 骨架，並處理即時追蹤品質與校正。 | [vision.py](opencv_mediapipe/vision.py)、[tracking.py](opencv_mediapipe/tracking.py) |

資料流為 **上傳影片 → OpenCV 解碼 → MediaPipe 擷取骨架 → 後端計次與評分 → 網頁顯示**。MediaPipe 模型隨專案放在 `opencv_mediapipe/assets/models/`。

## 評分規則

程式依上臂抬起再放下的過程計次，並在雙臂共同頂點判定下列項目。

| 項目 | 暫定合格門檻 |
| --- | --- |
| 左右手肘角度 | 每側 150–170° |
| 左右上臂開合幅度 | 每側至少 70° |

兩項都達標才記為合格。完成但幅度不足的嘗試仍會計次。骨架追蹤中斷或頂點手腕無法判讀時，該下標為「無法評估」。**整組合格率 = 合格下數 ÷ 可評估下數 × 100%**。若可評估下數為零，頁面會顯示「無可評估次數」。

評分門檻集中在 [backend/analysis.py](backend/analysis.py)。正式使用前，可用團隊錄製並人工標註的影片校準門檻與拍攝角度。
