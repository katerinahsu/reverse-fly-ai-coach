
const video = document.getElementById("camera");

const processedCamera =
    document.getElementById("processed-camera");

const startButton =
    document.getElementById("start-camera");

const stopButton =
    document.getElementById("stop-camera");

const statusText =
    document.getElementById("camera-status");

const feedback =
    document.getElementById("feedback");

const quality =
    document.getElementById("quality");

const overlay =
    document.getElementById("camera-overlay");

const armAngle =
    document.getElementById("arm-angle");

const calibrationStatus =
    document.getElementById("calibration-status");

const calibrationBanner =
    document.getElementById("calibration-banner");

const calibrationTitle =
    document.getElementById("calibration-title");

const calibrationMessage =
    document.getElementById("calibration-message");


// ==============================
// 1. 基礎設定
// ==============================

let stream = null;

let running = false;

let sessionId = null;

let timer = null;

let runId = 0;

let calibratingRequest = false;

// 自動校正準備時間
const PREPARATION_SECONDS = 8;

let preparationStart = null;

let autoCalibrationStarted = false;

const canvas = document.createElement("canvas");

const ctx = canvas.getContext("2d");


// ==============================
// 2. 開啟攝影機
// ==============================

async function startCamera() {

    if (running || stream) return;

    const currentRun = ++runId;

    startButton.disabled = true;

    try {

        if (!navigator.mediaDevices?.getUserMedia) {

            throw new Error(
                "請使用 HTTPS 或 localhost"
            );
        }

        const newStream =
            await navigator.mediaDevices.getUserMedia({

                video: {
                    facingMode: { ideal: "user" },
                    width: { ideal: 1280 },
                    height: { ideal: 720 }
                },

                audio: false
            });

        if (currentRun !== runId) {

            newStream.getTracks().forEach(
                track => track.stop()
            );

            return;
        }

        stream = newStream;

        video.srcObject = stream;

        await video.play();

        statusText.textContent =
            "正在載入人體辨識模型";

        feedback.textContent = "請稍候";

        overlay.classList.remove("hidden");

        const response = await fetch(
            "/api/start",
            { method: "POST" }
        );

        const result = await response.json();

        if (!response.ok || !result.success) {

            throw new Error(
                result.message || "模型啟動失敗"
            );
        }

        if (currentRun !== runId) {

            fetch("/api/stop", {

                method: "POST",

                headers: {
                    "X-Session-ID": result.session_id
                }

            }).catch(console.error);

            return;
        }

        sessionId = result.session_id;

        running = true;

        processedCamera.hidden = true;

        overlay.classList.add("hidden");

        stopButton.disabled = false;

        quality.textContent = "辨識中";

        calibrationStatus.textContent =
            "等待開始校正";

        analyzeFrame(currentRun);

    } catch (error) {

        if (currentRun !== runId) return;

        console.error(error);

        stopCamera();

        statusText.textContent =
            "無法開啟攝影機或辨識模型";

        feedback.textContent = error.message;
    }
}


// ==============================
// 3. 開始動作校正
// ==============================


async function startCalibration() {

    if (!running || calibratingRequest) return;

    const currentRun = runId;

    calibratingRequest = true;

    try {

        const response = await fetch(
            "/api/calibrate",
            {
                method: "POST",

                headers: {
                    "X-Session-ID": sessionId
                }
            }
        );

        const result = await response.json();

        if (currentRun !== runId) return;

        if (!response.ok || !result.success) {

            throw new Error(
                result.message || "無法開始校正"
            );
        }

        calibrationStatus.textContent =
            "校正中";

        showCalibration(
            "請保持起始姿勢",
            "身體前傾，雙手自然下垂"
        );

    } catch (error) {

        if (currentRun !== runId) return;

        console.error(error);

        stopCamera();

        statusText.textContent =
            "校正啟動失敗";

        feedback.textContent =
            "請重新按下開始訓練";

    } finally {

        if (currentRun === runId) {

            calibratingRequest = false;
        }
    }
}


// ==============================
// 4. 更新拍攝品質
// ==============================

function updateQuality(result) {

    const labels = {

        READY: "良好",

        CALIBRATING: "選擇分析側",

        LOW_QUALITY: "請調整位置",

        NO_PERSON: "未偵測人體"
    };

    quality.textContent =
        labels[result.quality_status]
        || "尚未分析";

    quality.style.color =
        result.quality_status === "READY"
            ? "#304F6D"
            : "#934323";

    armAngle.textContent =

        result.usable
            && Number.isFinite(result.arm_angle)

            ? result.arm_angle.toFixed(1) + "°"

            : "--";
}


// ==============================
// 5. 中文校正提示
// ==============================

function showCalibration(title, message) {

    calibrationBanner.hidden = false;

    calibrationTitle.textContent = title;

    calibrationMessage.textContent = message;
}


function updateCalibration(result) {

    const cal = result.calibration;

    if (!cal) return;

    const msg = cal.message || "";

    const seconds = msg.match(/\d+s/);

    const countdown = seconds
        ? "剩餘時間：" + parseInt(seconds[0]) + " 秒"
        : "";


    // 尚未開始校正

    // 自動開始校正前的準備階段
    if (cal.status === "WAIT_USER") {

        if (autoCalibrationStarted) return;

        // 拍攝品質不足，重新等待
        if (!result.usable) {

            preparationStart = null;

            calibrationStatus.textContent =
                "等待有效影像";

            showCalibration(
                "請調整攝影機位置",
                "確保肩膀、手肘、手腕及髖部入鏡"
            );

            return;
        }

        // 開始準備倒數
        if (preparationStart === null) {

            preparationStart = performance.now();
        }

        const elapsed =
            (performance.now() - preparationStart)
            / 1000;

        const remaining = Math.max(
            0,
            Math.ceil(
                PREPARATION_SECONDS - elapsed
            )
        );

        calibrationStatus.textContent =
            "準備校正中";

        showCalibration(
            "請準備起始姿勢",
            remaining + " 秒後自動開始校正"
        );

        // 倒數結束，自動校正
        if (remaining <= 0) {

            autoCalibrationStarted = true;

            startCalibration();
        }

        return;
    }


    // 校正失敗
    if (cal.status === "FAILED") {

        calibrationStatus.textContent =
            "重新校正中";

        showCalibration(
            "校正未通過",
            countdown
                ? countdown + "後重新校正，請放下手臂"
                : "請回到起始姿勢，準備重試"
        );

        return;
    }


    // 關鍵點品質不足
    if (!result.usable) {

        calibrationStatus.textContent =
            "等待有效影像";

        showCalibration(
            "請調整攝影機位置",
            "目前關鍵點無法可靠判讀"
        );

        return;
    }


    // 等待起始姿勢
    if (cal.status === "WAIT_START") {

        calibrationStatus.textContent =
            "確認起始姿勢";

        if (msg.includes("Lean forward")) {

            showCalibration(
                "請保持身體前傾",
                "雙手自然下垂"
            );

        } else if (msg.includes("Lower upper arm")) {

            showCalibration(
                "請放下手臂",
                "保持起始姿勢"
            );

        } else {

            showCalibration(
                "請保持起始姿勢",
                "身體前傾，雙手自然下垂"
            );
        }

        return;
    }


    // 試做動作
    if (cal.status === "TRIAL") {

        calibrationStatus.textContent =
            "試做校正中";

        if (msg.includes("Lower and hold")) {

            showCalibration(
                "請緩慢下放手臂",
                countdown + "　回到起始姿勢"
            );

        } else {

            showCalibration(
                "請向兩側抬舉手臂",
                countdown
            );
        }

        return;
    }


    // 校正成功
    if (cal.status === "PASSED") {

        if (result.training_ready) {

            calibrationStatus.textContent =
                "校正成功";

            showCalibration(
                "校正成功！",
                "已完成動作追蹤測試"
            );

        } else {

            calibrationStatus.textContent =
                "暫時無法判讀";

            showCalibration(
                "請調整拍攝位置",
                "等待可靠的角度資料"
            );
        }
    }
}


// ==============================
// 6. 持續分析攝影機影像
// ==============================

async function analyzeFrame(currentRun) {

    if (!running || currentRun !== runId) return;

    const startedAt = performance.now();

    try {

        if (
            video.videoWidth === 0
            || video.videoHeight === 0
        ) return;

        const scale = Math.min(

            1,

            768 / Math.max(
                video.videoWidth,
                video.videoHeight
            )
        );

        canvas.width = Math.round(
            video.videoWidth * scale
        );

        canvas.height = Math.round(
            video.videoHeight * scale
        );

        ctx.drawImage(
            video,
            0,
            0,
            canvas.width,
            canvas.height
        );

        const blob = await new Promise(resolve => {

            canvas.toBlob(
                resolve,
                "image/jpeg",
                0.8
            );
        });

        if (!blob) {

            throw new Error("影像擷取失敗");
        }

        if (!running || currentRun !== runId) return;

        const response = await (window.lastPoseRequest = fetch(
            "/api/analyze",
            {

                method: "POST",

                headers: {

                    "Content-Type": "image/jpeg",
                    ...window.ReverseFlyTraining.frameHeaders(),

                    "X-Session-ID": sessionId
                },

                body: blob
            }
        ));

        const result = await response.json();

        if (!running || currentRun !== runId) return;

        if (!response.ok || !result.success) {

            throw new Error(
                result.message || "影像分析失敗"
            );
        }

        processedCamera.src =
            "data:image/jpeg;base64," + result.image;

        processedCamera.hidden = false;

        updateQuality(result);

        if (!calibratingRequest) {

            updateCalibration(result);
        }

        // 將辨識及校正結果傳給訓練模組
        if (running && currentRun === runId) {

            window.dispatchEvent(
                new CustomEvent("pose-update", {
                    detail: result
                })
            );
        }

    } catch (error) {

        if (running && currentRun === runId) {

            console.error(error);

            window.dispatchEvent(
                new CustomEvent("pose-update", {
                    detail: {
                        usable: false,
                        training_ready: false
                    }
                })
            );

            quality.textContent = "分析暫時失敗";

            quality.style.color = "#934323";

            armAngle.textContent = "--";

            processedCamera.hidden = true;

            calibrationStatus.textContent =
                "等待恢復辨識";

            showCalibration(
                "暫時無法分析影像",
                "請確認攝影機及後端連線"
            );
        }

    } finally {

        if (running && currentRun === runId) {

            const elapsed =
                performance.now() - startedAt;

            timer = setTimeout(

                () => analyzeFrame(currentRun),

                Math.max(0, 100 - elapsed)
            );
        }
    }
}


// ==============================
// 7. 關閉攝影機
// ==============================

function stopCamera() {

    running = false;

    runId++;

    calibratingRequest = false;

    preparationStart = null;

    autoCalibrationStarted = false;

    clearTimeout(timer);

    const oldSession = sessionId;

    sessionId = null;

    if (stream) {

        stream.getTracks().forEach(
            track => track.stop()
        );

        stream = null;
    }

    video.srcObject = null;

    processedCamera.hidden = true;

    processedCamera.removeAttribute("src");

    calibrationBanner.hidden = true;

    overlay.classList.remove("hidden");

    statusText.textContent =
        "尚未開啟攝影機";

    feedback.textContent =
        "請按下開始訓練";

    quality.textContent = "尚未分析";

    quality.style.color = "#304F6D";

    armAngle.textContent = "--";

    calibrationStatus.textContent =
        "尚未開始";

    startButton.disabled = false;

    stopButton.disabled = true;

    // 通知訓練模組攝影機已關閉
    window.dispatchEvent(
        new Event("camera-stopped")
    );

    if (oldSession) {

        fetch("/api/stop", {

            method: "POST",

            headers: {
                "X-Session-ID": oldSession
            },

            keepalive: true

        }).catch(console.error);
    }
}


// ==============================
// 8. 按鈕事件
// ==============================

startButton.addEventListener(
    "click",
    startCamera
);

stopButton.addEventListener(
    "click",
    stopCamera
);


window.addEventListener(
    "pagehide",
    stopCamera
);
