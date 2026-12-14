# 反向飛鳥 AI 教練

整合 [integration 的 e810667](https://github.com/achi131830/reverse-fly-ai-coach/commit/e810667) 與原本三份錄影分析程式。請下載整個 main，保留共用的 [shared](shared/)。

| 版本 | 進入目錄 |
| --- | --- |
| [主程式](reverse-fly-ai-coach/) | `cd reverse-fly-ai-coach` |
| [網頁版](reverse-fly-ai-coach-web/) | `cd reverse-fly-ai-coach-web` |
| [網頁與命令列版](reverse-fly-ai-coach%202/) | `cd "reverse-fly-ai-coach 2"` |

## 啟動

使用 Python 3.12，進入選定的版本目錄後執行下列指令。Windows 請將 `.venv/bin/python` 換成 `.venv\Scripts\python.exe`。

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m frontend.web_app
```

開啟 [本機登入頁](http://127.0.0.1:8003/login)，第一次使用請建立帳號。一次啟動一版，按 Ctrl+C 關閉。首次啟動會建立 SQLite 資料庫。請勿提交本機資料庫。正式環境應另設 SESSION_SECRET，預設重啟後需重新登入。

## 功能與限制

- 即時訓練沿用 integration 的攝影機校正、倒數、重量設定、組間休息和成果頁。即時預設沿用前端計數，與錄影評分規則仍有差異。
- 首頁選「上傳影片」，拖曳單組 MP4、MOV、AVI 或 WebM，按「開始分析影片」。限制 100 MB、120 秒。點次數可跳回可預覽影片的動作頂點。
- 選填重量以單手計算。當次總負重按雙手重量乘以完成次數計算。錄影暫存檔處理完即刪除，結果不寫入歷史紀錄。完整重量歷史和 Wavelet 資料仍待串接。
- 新版頁面在 `shared/frontend`，帳號及歷史 API 在 `shared/backend`，資料庫在 `shared/database`。各版本的 `backend` 與 `opencv_mediapipe` 負責錄影分析。GitHub 完整專案使用同層的 shared，各獨立 ZIP 內含一份 shared。

## 評分規則

程式依上臂抬起再放下的過程計次，並在雙臂共同頂點判定下列項目。

| 項目 | 暫定合格門檻 |
| --- | --- |
| 左右手肘角度 | 每側 150–170° |
| 左右上臂開合幅度 | 每側至少 70° |

兩項都達標才記為合格。完成但幅度不足的嘗試仍會計次。骨架追蹤中斷或頂點手腕無法判讀時，該下標為「無法評估」。**整組合格率 = 合格下數 ÷ 可評估下數 × 100%**。若可評估下數為零，頁面會顯示「無可評估次數」。

評分門檻集中在 [backend/analysis.py](reverse-fly-ai-coach/backend/analysis.py)。正式使用前，可用團隊錄製並人工標註的影片校準門檻與拍攝角度。
