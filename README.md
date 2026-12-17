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

## Gradio 展示介面（app.py）

課堂展示可用根目錄的 `app.py`，它呼叫與正式網站相同的分析程式，只分析、不寫入資料庫。

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py                                   # 網頁介面：http://127.0.0.1:7860
.venv/bin/python app.py --cli 影片.mp4 --out outputs       # 命令列：輸出 CSV 與圖表
```

輸出包含整組合格率、逐下判定、關節角度、角速度與小波圖，以及摘要、逐下明細、關節角度、統計四份 CSV。展示影片含個人影像，不放在 GitHub（`demo/` 已列入 `.gitignore`）。

## 訓練與紀錄

- 登入後選擇即時訓練或上傳單組錄影。即時模式先完成校正與倒數，點「結束訓練」才會儲存，暫停或換組會切斷動作週期。請讓雙肩、手肘、手腕和髖部都入鏡。
- 錄影支援 MP4、MOV、AVI、WebM，限制 100 MB、120 秒。預設僅分析；勾選儲存（API 使用 `save=true`）且有有效骨架與完整動作才寫入歷史。點選次數可回到影片的動作頂點。選填的組數和次數只作為目標。
- 每次訓練的重量以單手公斤計，兩手總負重為單手重量乘以二再乘完成次數。0 kg 表示徒手，未知重量與其總負重留空。歷史清單可重新開啟有詳細資料的報告。
- 即時與錄影都不儲存零次或只有未完成動作的訓練。已完成的動作分為達標（`correct`）、未達標（`incorrect`）及資料不足（`unreadable`），三類都計入總負重。
- 成果頁提供訓練摘要、逐次明細、關節角度與小波功率四種 CSV，並可透過瀏覽器列印為 PDF。缺少的分析資料不補值。逐次明細使用同一個登入保護的 `GET /api/history/{sid}/reps.csv`。
- 逐幀角度與小波使用肩軸外展投影（`count_angle_definition`）。逐次 `left_lift_deg`、`right_lift_deg` 為相容欄位，應依 `peak_angle_definition` 解讀。站姿評分採軀幹橫斷面水平外展，舊資料無法確定公式時標為 `unknown`。
- 驗收範圍（基底 `155f568`）：Windows、Python 3.11.9、Chrome，以主程式目錄的 `python -m frontend.web_app` 啟動。隔離攝影機設定 640×360、15 FPS 並非正式預設。1 位使用者兩輪共做 7 次，計次器記錄 7 次，全部判為 `incorrect`。姿勢評分仍待驗證，不能推論整體準確率或其他評分版本的表現。
- Windows 預設使用 `%LOCALAPPDATA%\ReverseFlyAI\data\workout.db`，可在啟動前設定 `DATABASE_PATH` 指向其他絕對檔案路徑。紀錄包含個人帳號、訓練設定、逐下結果、錯誤原因與角度時間序列。原始影像不寫入資料庫，錄影暫存檔於處理完刪除。舊資料若缺逐幀值無法回算小波。
- 三個版本共用 `shared`。下載 GitHub 專案時請保留整個 main。請以單一伺服器程序啟動，攝影機服務一次供一人使用。同一 Windows 使用者的新版副本預設共用同一資料庫。
- 新版網頁使用 `frontend.web_app`，舊版 legacy 及早期逐幀測試 API 僅供對照。即時和錄影的取樣頻率、遮擋和壓縮可能造成差異。

## Week 6 與 Week 7

報告可切換左右手肘和左右上臂。Week 6 依有效角度計算平均、母體標準差、最小、最大、ROM 和 CV。角速度先排除與 5 幀中位數相差超過 15° 的骨架跳點、再以 5 幀移動中位數平滑後微分，只在連續有效影格間計算；最大值仍可能受持續數幀的追蹤跳動影響，另提供平均與最大絕對角速度。可下載 CSV 或透過列印選擇 PDF。

Week 7 依課堂 Morlet 方法計算功率，使用 ω₀ = 6 與 65 個頻率。每段至少 32 個連續有效樣本，重採樣後下限為 0.5 Hz 與兩週期條件的較大者，上限為 6 Hz 與取樣率四分之一的較小者。邊界、休息與缺失區段遮罩為灰色，資料不足時不繪圖。圖表描述 MediaPipe 的動作訊號，不作疲勞判定或不同模型的準確度比較。

`shared/backend/training.py` 統一逐幀流程，`reports.py` 管理歷史與分析 API，`features.py` 負責統計與小波。網頁資源集中在 `shared/frontend`。各版本 `backend/analysis.py` 提供 3D 角度與評分函式。

## 評分規則

三版共用 `shared/thresholds.csv`。修改後重啟服務即可。手肘內夾角含兩側邊界，等同屈曲 10–45°。站姿俯身以肩線投影計次，以軀幹橫斷面估算頂點水平外展。歷史紀錄沿用當次門檻。

詳見 `shared/SCORING.md`。新增部位時，在 `shared/thresholds.csv` 新增一列並指定 exercise 和 metric，再加入量測、判定、提示及邊界測試。單獨添加設定不會啟用新的評分項目。

程式依上臂抬起再放下的過程計次，並在雙臂共同頂點判定下列項目。

| 項目 | 暫定合格門檻 |
| --- | --- |
| 左右手肘角度 | 每側 135–170° |
| 左右上臂開合幅度 | 每側 80–110° |

左右手肘及左右水平外展各占 25%。理想、可以、有疑慮、不合格依序給 100、85、60、0 分。90 分以上理想，75 至未滿 90 分可以，60 至未滿 75 分有疑慮，低於 60 分不合格。單項有疑慮時最高為可以，任何單項不合格則整下不合格。軀幹偏移 P95 和連續超標滿 0.2 秒時，超過 10° 最高可以，超過 15° 不合格。限制只改等級，保留原始加權分數。錄影請先維持雙臂下垂的俯身姿勢 2 秒。完成但幅度不足的嘗試仍會計次。骨架追蹤中斷或頂點手腕無法判讀時，該下標為「無法評估」。**整組合格率 = 合格下數 ÷ 可評估下數 × 100%**。若可評估下數為零，頁面會顯示「無可評估次數」。

評分門檻集中在 [shared/thresholds.csv](shared/thresholds.csv)，角度計算與計分函式在 [backend/analysis.py](reverse-fly-ai-coach/backend/analysis.py)。正式使用前，可用團隊錄製並人工標註的影片校準門檻與拍攝角度。

## 會員動作回放

錄影預設僅預覽，完成分析後可直接開啟 3D 回放與真人疊圖。未勾選儲存時，關閉頁面後無法從歷史取回。若要留下本次紀錄，可在原頁勾選儲存後再次分析。從首頁或歷史紀錄可重看已儲存的動作。新錄影支援真人疊圖，從歷史回看需在瀏覽器選取同一原檔。即時訓練可使用 3D 模式。舊紀錄保留原有報告，缺少骨架資料時無法重建。詳見 `shared/REPLAY.md`。

舊版資料不會自動搬移。要沿用既有正式資料庫，請先備份，再將 `DATABASE_PATH` 設為該檔案的絕對路徑。Railway 請掛載持久化磁碟至 `/data`，設定 `DATABASE_PATH=/data/workout.db`。請勿在不同機器間同步使用中的 SQLite。

備份時在 `shared` 目錄以與網站相同的環境設定執行 `python -m database.backup 路徑/新備份.db`，目的檔案必須尚未存在。備份會包含已提交的 WAL 內容，並檢查完整性。請勿單獨複製使用中的主檔、刪除 WAL 或 SHM，或將資料庫、備份與個人影片上傳至 GitHub。測試請用 pytest，手動驗收另設獨立的 `DATABASE_PATH`。

## 程式導讀

[檔案用途、技能與測試片計分範例](shared/LEARNING.md)
