# Reverse Fly AI Coach｜俯身飛鳥 AI 教練

**以電腦視覺、3D 人體姿態估計與動作訊號分析，為站姿俯身反向飛鳥提供即時訓練回饋。**

本專案將攝影機姿態辨識、運動計次、關節角度評分、訓練紀錄與 3D 動作回放整合成一個可直接使用的 Web 應用。使用者不需要穿戴感測器，只需攝影機或已錄製的訓練影片，即可查看動作過程與分析結果。

🌐 **[立即體驗公開網站](https://reverse-fly-ai-coach.onrender.com/)**

> 公開網站是個人作品集展示版本。首次開啟可能需要等待服務喚醒；帳號與訓練資料可能隨服務重啟而清除。請勿使用常用密碼或上傳敏感影片。

## 專案特色

| 功能 | 說明 |
| --- | --- |
| 即時姿態辨識 | 瀏覽器端 MediaPipe Pose Landmarker 偵測人體骨架，顯示即時辨識與拍攝品質。 |
| 自動校正與計次 | 依初始姿勢校正，自動進入訓練；支援組數、次數、休息時間、重量設定與暫停。 |
| 影片動作分析 | 上傳單組訓練影片，取得整組合格率、逐次判定、角度及動作頂點。 |
| 動作評分 | 分析雙側手肘內角與水平外展，並搭配軀幹偏移限制及動作品質指標。 |
| 3D 動作回放 | 實測與參考人偶並排或重疊，可調整視角、速度及逐幀查看；錄影另支援原片對照與真人疊圖。 |
| 關節訊號分析 | 關節角度統計、角速度與 Morlet 小波時頻分析，提供 CSV 及列印 PDF。 |
| 會員與歷史紀錄 | 帳號註冊、登入、訓練摘要、累積負重、連續訓練及個人最佳紀錄。 |

## 系統架構

```mermaid
flowchart TD
    A[即時攝影機] --> B[瀏覽器 MediaPipe 姿態辨識]
    B --> C[本地校正與骨架顯示]
    B --> D[非同步骨架批次傳輸]
    D --> G[FastAPI / Flask 整合服務]
    E[上傳影片] --> G
    G --> F[OpenCV 與 Python MediaPipe 影片分析]
    F --> H[計次、評分與統計分析]
    G --> H
    H --> I[SQLite 訓練紀錄]
    H --> J[成果報告與 Three.js 3D 回放]
    I --> J
```

### 即時辨識效能最佳化

早期即時辨識流程需要將影格傳至伺服器並等待回應。公開部署後，網路延遲可能造成取樣不連續、影像更新緩慢及校正中斷，因此將高頻辨識與校正移至瀏覽器執行。

- **瀏覽器端推論：** 使用 MediaPipe Tasks Vision（WASM），優先 GPU、初始化失敗時改用瀏覽器 CPU。
- **本地校正：** 根據擷取時間與骨架座標更新校正狀態，不等待遠端 API 回應。
- **非同步批次傳輸：** 即時模式預設僅傳送骨架座標、可見度與時間資訊；依擷取時的訓練狀態有序分批傳送，不需逐幀等待往返。批次仍可能因網路速度產生延遲。
- **共用後端分析：** 計次、評分、訓練成果及歷史紀錄仍由 Python 服務處理。保留原伺服器辨識路徑作為對照。
- **頁面內嵌回放：** 上傳影片分析後直接在原頁開啟及收合 3D 回放，不需新增瀏覽器分頁或重新上傳。

## 技術棧

| 類別 | 技術 |
| --- | --- |
| 前端 | HTML、CSS、JavaScript、響應式排版 |
| 電腦視覺 | MediaPipe Pose Landmarker（Lite）、OpenCV、WASM |
| 3D 視覺化 | Three.js、WebGL 2 |
| 後端 | Python 3.12、FastAPI、Flask、Uvicorn |
| 資料分析 | NumPy、統計特徵、角速度、Morlet Wavelet |
| 資料庫 | SQLite |
| 展示工具 | Gradio、Matplotlib |
| 版本控制與部署 | Git、GitHub、Docker、Render |

## 使用方式

1. 開啟[公開網站](https://reverse-fly-ai-coach.onrender.com/)，註冊展示用帳號並登入。
2. **即時訓練：** 設定訓練組數、次數、休息時間與單手重量，允許攝影機存取。讓雙肩、手肘、手腕和髖部入鏡，依畫面指示完成校正與倒數後訓練，點「結束訓練」儲存結果。
3. **上傳影片：** 選擇或拖曳單組影片，選填重量及目標，開始分析。建議固定鏡頭，片頭維持雙臂下垂俯身起始姿勢 2 秒，片尾保留手臂回落畫面。
4. 查看合格率、逐下角度、動作建議、3D 回放與完整分析報告；需要保留錄影分析紀錄時，應勾選儲存後分析。

| 影片限制 | Render 展示版 | 本機版 |
| --- | --- | --- |
| 檔案格式 | MP4、MOV、AVI、WebM | MP4、MOV、AVI、WebM |
| 最大檔案 | 20 MB | 100 MB |
| 最長影片 | 30 秒 | 120 秒 |

檔案能否在瀏覽器直接預覽仍取決於影片編碼；建議使用 H.264 MP4。錄影預設只分析不保存歷史，勾選儲存且有可用骨架與完整動作才寫入紀錄。原始影片不寫入資料庫。

## 本機安裝

### 網頁版（推薦）

需安裝 Python 3.12、Git，並使用支援 WebGL 2 的瀏覽器。請下載完整的 `deploy/render` 分支，保留共用的 `shared/` 目錄。

```bash
git clone -b deploy/render https://github.com/katerinahsu/reverse-fly-ai-coach.git
cd reverse-fly-ai-coach

python -m venv .venv
.venv/bin/python -m pip install -r requirements-render.txt
.venv/bin/python scripts/install_browser_pose.py

cd reverse-fly-ai-coach-web
../.venv/bin/python -m frontend.web_app
```

Windows PowerShell：

```powershell
git clone -b deploy/render https://github.com/katerinahsu/reverse-fly-ai-coach.git
cd reverse-fly-ai-coach

py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-render.txt
.\.venv\Scripts\python.exe scripts/install_browser_pose.py

cd reverse-fly-ai-coach-web
..\.venv\Scripts\python.exe -m frontend.web_app
```

開啟 [http://127.0.0.1:8003/login](http://127.0.0.1:8003/login)。首次啟動會建立 SQLite 資料庫及會員結構。瀏覽器辨識資源由安裝腳本下載固定版本、驗證套件完整性並放至共用靜態目錄。一次啟動一個版本、單一伺服器程序，按 Ctrl+C 停止。

### 原課堂整合版本

三個入口共用核心程式及網頁資源。完成上述根目錄環境安裝後，可選擇以下其一啟動 `frontend.web_app`：

| 版本 | 目錄 |
| --- | --- |
| [主程式](reverse-fly-ai-coach/) | `reverse-fly-ai-coach` |
| [網頁版](reverse-fly-ai-coach-web/) | `reverse-fly-ai-coach-web` |
| [網頁與命令列版](reverse-fly-ai-coach%202/) | `reverse-fly-ai-coach 2` |

### Gradio 與命令列展示

課堂展示亦可使用根目錄的 `app.py`。此入口呼叫共用分析程式，只分析、不寫入資料庫。在專案根目錄執行：

```bash
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
.venv/bin/python app.py --cli "影片.mp4" --out outputs
```

Gradio 預設網址為 http://127.0.0.1:7860。命令列輸出摘要、逐下明細、關節角度、統計 CSV 與圖表。展示影片含個人影像，不應提交至 GitHub。

## 雲端部署（Render + Docker）

正式展示分支為 `deploy/render`。根目錄的 [Dockerfile](Dockerfile) 使用 Python 3.12 slim、安裝 MediaPipe 及 OpenCV 需要的 Linux 系統函式庫（包含 libGLES、EGL），並於建置時安裝瀏覽器辨識資源。

- 在 Render 建立 Web Service，連結此 GitHub repository，選擇 `deploy/render` 分支及 **Docker** runtime。
- 使用 repository 根目錄與 `Dockerfile`；容器在 `reverse-fly-ai-coach-web/` 目錄執行 `python -m frontend.web_app`。
- 在 Environment 設定高強度、隨機產生的 `SESSION_SECRET`（不得提交至 GitHub）。在 Render 環境由程式監聽 `0.0.0.0` 與平台提供的 `PORT`。
- 本展示版使用暫存資料庫，重啟後 session 會失效；免費服務資源有限，辨識工作一次供一個使用者，忙碌時請稍候。若要長期保存紀錄，需要另外規劃持久化儲存、備份及正式服務容量。

## 運動評分與資料分析

### 逐下判定

以肩軸外展投影進行計次與尋找雙臂共同頂點，另外以 3D 軀幹橫斷面的水平外展估算頂點幅度。

| 項目 | 暫定合格門檻 |
| --- | --- |
| 左右手肘內角 | 每側 135–170°（屈曲 10–45°） |
| 左右上臂水平外展 | 每側 80–110° |

左右手肘、左右水平外展各占 25%。單項理想、可以、有疑慮、不合格分別計 100、85、60、0 分。加權分數 90 以上為理想、75 至未滿 90 為可以、60 至未滿 75 為有疑慮、低於 60 為不合格。單項有疑慮時最高為可以，任何單項不合格則整下不合格。

軀幹偏移 P95 與連續超標時間同時達門檻（至少 0.2 秒）時，超過 10° 最高為可以，超過 15° 為不合格。限制只改等級，不改原始加權分數。完成但幅度不足的嘗試仍會計次；追蹤中斷或頂點手腕無法判讀時，標示「無法評估」。

**整組合格率 =（理想 + 可以的下數）÷ 可評估下數 × 100%。** 無法評估排除；無可評估次數時不計算百分比。

每次的總負重以單手重量（kg）× 2 × 完成次數計算，含達標、未達標與資料不足的完整動作；0 kg 表示徒手，未知重量保留缺值。沒有完成動作的訓練不儲存。

整組品質分數為另一組獨立指標，不影響逐下評級；計入左右差異、軀幹及髖部穩定、節奏與小波頻譜重疊等可用項目，缺測排除並回報覆蓋率。完整規則與權重見 [SCORING.md](shared/SCORING.md)。

### 關節角度與角速度

依有效角度計算平均值、母體標準差、最小值、最大值、活動範圍（ROM）及變異係數（CV）。角速度先排除與 5 幀中位數相差超過 15° 的骨架跳點，再以 5 幀移動中位數平滑後微分；只在連續有效影格間計算。提供平均與最大絕對角速度，最大值仍可能受持續追蹤跳動影響。

逐幀角度與小波採肩軸外展投影（`count_angle_definition`）；逐次相容欄位 `left_lift_deg`、`right_lift_deg` 須依 `peak_angle_definition` 解讀。站姿頂點評分採軀幹橫斷面水平外展；不明舊公式標為 `unknown`。

### Morlet 小波時頻分析

使用 Morlet 小波（ω₀ = 6、65 個頻率）計算功率。每段至少 32 個連續有效樣本；重採樣後，分析下限取 0.5 Hz 與兩週期條件的較大者，上限取 6 Hz 與取樣率四分之一的較小者。邊界、休息與缺失區段遮罩為灰色，資料不足時不繪圖。

圖表描述 MediaPipe 所估計的動作訊號，**不作疲勞判定、醫療診斷或不同模型的準確率比較**。

## 動作回放與資料隱私

- 影片分析頁面內提供真人疊圖、原片對照、3D 並排與 3D 重疊。未儲存的分析結果僅在本次頁面有效；關閉或重新整理後無法從歷史取回。
- 歷史紀錄若具備骨架資料即可重開 3D 回放；錄影的真人疊圖需在瀏覽器重新選取同一原檔，透過 SHA-256 雜湊校驗。即時紀錄沒有原始影片，僅支援 3D 回放。
- 3D 參考模型是依個人骨架比例建立的運動學示意；實測人偶依可用關節資料重建，不代表完整人體還原。
- 預設即時辨識在瀏覽器處理影像，僅傳骨架資料；舊伺服器對照模式會傳送影格。上傳影片分析則必須將影片送至伺服器，暫存影片處理完刪除。
- 成果報告提供訓練摘要、逐次明細、關節角度、小波功率四種 CSV 及瀏覽器列印 PDF。缺值不補；逐次明細使用登入保護的 `GET /api/history/{sid}/reps.csv`。

詳見 [REPLAY.md](shared/REPLAY.md)。

## 資料庫與備份

本機使用 SQLite。Windows 預設路徑為 `%LOCALAPPDATA%\ReverseFlyAI\data\workout.db`，可在啟動前以 `DATABASE_PATH` 指定絕對路徑。舊版資料不自動搬遷；同一 Windows 使用者的新版副本可能共用預設資料庫。不要同步不同機器間使用中的 SQLite，也不要提交資料庫、備份或個人影片。

公開展示版不可視為永久會員資料儲存服務。若需沿用資料庫，先備份並設定 `DATABASE_PATH`。在 `shared` 目錄以相同執行環境操作：

```bash
python -m database.backup 路徑/新備份.db
```

目的檔案必須尚未存在。備份會包含已提交的 WAL 內容並檢查完整性；請勿單獨複製使用中的主檔或刪除 WAL、SHM 檔案。

## 專案目錄

```text
reverse-fly-ai-coach/
├── reverse-fly-ai-coach/       # 主程式
├── reverse-fly-ai-coach-web/   # 網頁版與部署入口
├── reverse-fly-ai-coach 2/     # 另一整合入口
├── shared/
│   ├── frontend/              # 共用 HTML、CSS、JS、模型與視覺化
│   ├── backend/               # 訓練、計次、成果、統計與回放
│   ├── database/              # SQLite、會員與訓練紀錄
│   └── thresholds.csv         # 評分門檻
├── scripts/                   # 瀏覽器資源安裝與檢查
├── tests/                     # 測試
├── app.py                     # Gradio / CLI
├── Dockerfile                 # Render 部署
├── requirements-render.txt    # 部署環境依賴
└── README.md
```

核心檔案：

- [shared/frontend/static/js/browser_pose.js](shared/frontend/static/js/browser_pose.js)：瀏覽器骨架辨識。
- [shared/frontend/static/js/local_calibration.js](shared/frontend/static/js/local_calibration.js)：本地校正及追蹤品質。
- [shared/frontend/static/js/pose_batch.js](shared/frontend/static/js/pose_batch.js)：非同步批次傳輸。
- [shared/backend/training.py](shared/backend/training.py)：統一逐幀訓練流程。
- [shared/backend/reports.py](shared/backend/reports.py)：歷史紀錄與分析 API。
- [shared/backend/features.py](shared/backend/features.py)：統計與小波。
- [shared/frontend/static/js/motion.js](shared/frontend/static/js/motion.js)：動作回放。
- [backend/analysis.py](reverse-fly-ai-coach/backend/analysis.py)：3D 角度與評分函式。
- [shared/thresholds.csv](shared/thresholds.csv)：共用門檻；修改後重啟，新增部位需一併實作量測、判定、提示及測試。

更多程式導讀與測試範例：[LEARNING.md](shared/LEARNING.md)。

## 驗收與限制

公開展示版本已完成使用者手動功能測試，包括登入與註冊、即時辨識與校正、訓練計次、歷史紀錄、上傳影片分析、3D 回放及前端介面。測試通過代表功能可操作，不代表姿勢評分具有經驗證的準確率。可在本機執行 pytest，手動測試請使用獨立的 `DATABASE_PATH`。

早期基底 `155f568` 曾於 Windows、Python 3.11.9、Chrome 完成單人兩輪共 7 次動作，計次器記錄 7 次，均判為未達標；那次隔離攝影機測試（640×360、15 FPS）不代表正式預設或新版準確率。

實際辨識受光線、鏡頭視角、遮擋、影片壓縮、取樣頻率與裝置效能影響。評分規則與門檻屬課程實驗設定，後續可透過人工標註影片校準及驗證。本系統為學習與作品展示用途，不取代專業運動指導。

## 專案來源與個人作品集版本

本專案源自東吳大學資料科學系動作捕捉課程的團隊專題，整合 [原團隊 repository](https://github.com/achi131830/reverse-fly-ai-coach) 的 [integration commit e810667](https://github.com/achi131830/reverse-fly-ai-coach/commit/e810667) 與原本三份錄影分析程式。

個人作品集版本在團隊成果基礎上，著重前端介面、攝影機串接、姿態辨識與訓練流程，以及後續 Docker / Render 公開部署、瀏覽器端效能最佳化與回放介面整合。保留原團隊程式來源與既有共用分析模組。
