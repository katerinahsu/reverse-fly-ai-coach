# 反向飛鳥 AI 教練｜錄影分析

用 OpenCV 讀取一組反向飛鳥的錄影，再用 MediaPipe Pose Landmarker 擷取骨架。終端機會顯示每一下的完成時間、左右開合幅度、左右頂點手肘角度、未達標原因，以及整組合格率。

## 安裝與執行

建議使用 Python 3.12。在解壓後的專案目錄執行。Windows 可用 `.venv\Scripts\python.exe` 取代 `.venv/bin/python`。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
curl -fL https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task -o pose_landmarker_lite.task
.venv/bin/python analyze_video.py "我的反向飛鳥.mp4"
```

也可以從 [MediaPipe 官方文件](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker) 取得模型。模型放在其他位置時使用 `--model "/path/to/model.task"`。用 `--target-lift 65` 可將幅度門檻調成 65°。

請拍攝單人、固定機位、單組的俯身雙手反向飛鳥。鏡頭先放在正面偏斜的位置，讓左右肩、肘、手腕全程入鏡。錄影開頭和結尾留一小段雙臂放下的畫面，讓程式看到完整的起訖。

## 判定方式

- **逐下計數**。看到起始位置後，任一側抬到 25°，雙臂再回到 15° 或以下，就記為一次嘗試。幅度不足的嘗試依然計次，影片截斷的半下不計次。
- **幅度**。用 MediaPipe 的 3D 估計計算上臂沿肩線向外延伸的比例，再換算成 0–90°。上臂完全沿肩線向外時為 90°。左右各自的峰值預設都要達到 70°，這是專題的暫定門檻。
- **手肘**。在左右各自幅度最大的影格，沿用原專案的 150–170° 手肘判定。雙側幅度和雙側手肘都達標，該下才合格。
- **資料不足**。頂點手腕不可見，或動作中可用肩肘訊號中斷超過 250 毫秒，會顯示「無法評估」。合格率是合格下數除以可評估下數，分母為零時顯示「無可評估次數」。完全遮擋的動作可能無法計次。

這個流程假設影片是在做俯身雙手反向飛鳥。單鏡頭估計會受拍攝方向、遮擋和晃動影響，建議用你們實際錄製並人工標註的影片校準門檻。

## 測試

```bash
.venv/bin/python -m unittest discover -s tests
```

測試包含原本的角度與計次流程，以及完整動作、幅度不足、手肘不合格、遮擋和影片首尾截斷等情況。
