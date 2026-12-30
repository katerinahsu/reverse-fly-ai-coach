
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

let opening = false;
let failures = 0;
let pendingFrame = null;
let calibrationAbort = null;
let closing = Promise.resolve();
const BACKOFF = [500, 1500];

function connectionMessage(error) {
    if (error.status === 401)
        return "登入已過期，請重新登入";

    if (error.status === 409)
        return "辨識工作階段已失效，請重新開始訓練";

    if (error.status === 423)
        return "辨識服務目前使用中，請稍後再試";

    if (error.status === 408)
        return "影像上傳逾時，請重新開啟攝影機";

    if (error.status >= 500)
        return "分析服務異常，請稍後重新開始訓練";

    if (error.name === "TimeoutError")
        return "分析服務逾時，請確認連線後重新開始";

    return error.message || "請檢查攝影機與後端連線";
}

// Cover response body reads as well as the initial connection.
async function cameraPost(path, options, timeout, controller = new AbortController()) {
    const deadline = setTimeout(() => controller.abort(new DOMException("連線逾時", "TimeoutError")), timeout);
    try {
        const response = await fetch(path, {method: "POST", ...options, signal: controller.signal});
        if (!response.ok) {
            throw Object.assign(new Error("請求失敗 (" + response.status + ")"), {status: response.status});
        }
        const data = await response.json();
        if (!data.success) throw new Error(data.message || "辨識服務無法使用");
        return data;
    } catch (error) {
        if (controller.signal.aborted) throw controller.signal.reason;
        if (error instanceof TypeError) throw new Error("後端連線中斷，請確認連線後重新開始");
        throw error;
    } finally {
        clearTimeout(deadline);
    }
}

async function closeSession(id, token) {
    if (!id) return;
    try {
        const headers = {"X-Session-ID": id};
        if (token) headers["X-Workout"] = token;
        await cameraPost("/api/stop", {headers, keepalive: true}, 3000);
    } catch (error) {
        console.warn("本機攝影機已關閉，後端停止未確認", error.status || error.name);
    }
}

// 自動校正準備時間
const PREPARATION_SECONDS = 8;

let preparationStart = null;

let autoCalibrationStarted = false;

const canvas = document.createElement("canvas");

const ctx = canvas.getContext("2d");

const browserOverlay = document.getElementById("browser-pose-overlay");
// Opt back into the original server path with &pose=server for comparison.
const useBrowserPose = new URLSearchParams(location.search).get("pose") !== "server";
let browserPose = null;
let localCalibration = null;
let browserBatch = null;
let lastBuffered = -Infinity;
let lastHeartbeat = -Infinity;
let lastLocalLog = 0;


// ==============================
// 2. 開啟攝影機
// ==============================

async function startCamera() {

    if (running || opening || stream) return;
    opening = true;
    failures = 0;
    stopButton.disabled = false;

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
                    width: { ideal: 640 },
                    height: { ideal: 360 },
                    frameRate: { ideal: 15 }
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

        const track = stream.getVideoTracks()[0];
        const {width, height, frameRate} = track.getSettings();
        console.info("攝影機實際設定", {width, height, frameRate});
        track.addEventListener("ended", () => {
            if (currentRun === runId) stopCamera("攝影機已中斷，請重新連接裝置");
        }, {once: true});
        video.srcObject = stream;
        await video.play();
        await closing;
        if (currentRun !== runId) return;

        statusText.textContent = "正在載入人體辨識模型";
        feedback.textContent = "請稍候";
        overlay.classList.remove("hidden");

        let Batch;
        if (useBrowserPose) {
            const [{createBrowserPose}, {LocalCalibration}, {PoseBatch}] = await Promise.all([
                import("/static/js/browser_pose.js?v=2"),
                import("/static/js/local_calibration.js?v=1"),
                import("/static/js/pose_batch.js?v=1")
            ]);
            const engine = await createBrowserPose();
            if (currentRun !== runId) {
                engine.close();
                return;
            }
            browserPose = engine;
            localCalibration = new LocalCalibration();
            Batch = PoseBatch;
            lastBuffered = -Infinity;
            lastHeartbeat = performance.now();
            lastLocalLog = 0;
        }

        // A stopped initialization can still allocate a server session.
        // Serialize its cleanup before permitting the next model start.
        const pending = cameraPost("/api/start", useBrowserPose ? {
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({mode: "browser"})
        } : {}, 20000);
        closing = pending.then(result => {
            if (currentRun !== runId) return closeSession(result.session_id);
        }, () => {});
        const result = await pending;
        if (currentRun !== runId) return;
        if (!result.session_id) throw new Error("未取得辨識工作階段");
        sessionId = result.session_id;
        opening = false;
        running = true;

        processedCamera.hidden = true;

        overlay.classList.add("hidden");

        stopButton.disabled = false;

        quality.textContent = "辨識中";

        calibrationStatus.textContent =
            "等待開始校正";

        if (browserPose) {
            const id = sessionId;
            browserBatch = new Batch(async (frames, headers) => {
                const started = performance.now();
                const response = await cameraPost("/api/analyze", {
                    headers: {"Content-Type": "application/json", ...headers, "X-Session-ID": id},
                    body: JSON.stringify({frames})
                }, 15000);
                if (response.count !== frames.length) throw new Error("分析影格數未確認");
                console.info("Browser batch", {apiMs: Math.round(performance.now()-started),
                    count: response.count, group: headers["X-Set"],
                    torsoReady: response.torso_ready, bilateralReady: response.bilateral_ready, queued: browserBatch?.queue.length});
                return response;
            }, (result, headers) => {
                if (!running || currentRun !== runId || !headers["X-Workout"]) return;
                window.dispatchEvent(new CustomEvent("browser-batch-result", {
                    detail: {result, group: Number(headers["X-Set"]),
                        calibrating: headers["X-Calibration"] === "1"}
                }));
            }, error => {
                console.error("骨架傳送未確認", error);
                if (currentRun === runId) stopCamera("部分分析資料未確認，" + connectionMessage(error));
            });
            browserPose.start(video, browserOverlay, error => {
                console.error("瀏覽器姿態辨識失敗", error);
                if (currentRun === runId) stopCamera("瀏覽器辨識失敗，請重新開始");
            }, sample => handleBrowserSample(currentRun, sample));
            timer = setInterval(() => {
                if (currentRun !== runId || !browserPose) return;
                if (performance.now() - (browserPose.latest?.capturedAt ?? browserPose.origin) > 5000)
                    stopCamera("攝影機沒有新影格，請重新開始");
            }, 500);
        } else analyzeFrame(currentRun);

    } catch (error) {

        if (currentRun !== runId) return;

        stopCamera(error.name === "NotAllowedError"
            ? "請允許攝影機權限後再試" : connectionMessage(error));
    }
}


// ==============================
// 3. 開始動作校正
// ==============================


async function startCalibration() {

    if (!running || calibratingRequest) return;

    if (localCalibration) {
        localCalibration.start();
        calibrationStatus.textContent = "校正中";
        showCalibration("請保持起始姿勢", "身體前傾，雙手自然下垂");
        return;
    }

    const currentRun = runId;

    calibratingRequest = true;

    try {

        calibrationAbort = new AbortController();
        await cameraPost("/api/calibrate", {
            headers: {"X-Session-ID": sessionId}
        }, 8000, calibrationAbort);
        if (currentRun !== runId) return;
        calibrationStatus.textContent =
            "校正中";

        showCalibration(
            "請保持起始姿勢",
            "身體前傾，雙手自然下垂"
        );

    } catch (error) {

        if (currentRun !== runId) return;

        stopCamera(connectionMessage(error));
    } finally {

        if (currentRun === runId) {

            calibrationAbort = null;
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

        const reason = cal.failure_reason || "";
        const hints = [
            ["Tracking lost", "人體追蹤中斷"],
            ["Tracking side", "分析側改變"],
            ["Valid ratio", "有效骨架比例不足"],
            ["Raise change", "抬舉幅度不足"],
            ["Raise not sustained", "抬舉維持時間不足"],
            ["Did not confirm return", "未確認回到起始姿勢"]
        ].filter(([key]) => reason.includes(key)).map(([, label]) => label);
        showCalibration(
            "校正未通過",
            [...hints, countdown
                ? countdown + "後重新校正"
                : "請回到起始姿勢，準備重試"].join("；")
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

// Local capture/calibration never waits for a remote request.
function handleBrowserSample(currentRun, sample) {
    if (!running || currentRun !== runId) return;
    const result = localCalibration.update(sample.payload);
    // Capture the training section BEFORE the local event can change it.
    const headers = window.ReverseFlyTraining.frameHeaders();
    if (result.gap && result.calibration.status === "WAIT_USER")
        preparationStart = null;
    updateQuality(result);
    updateCalibration(result);
    if (running && currentRun === runId) {
        window.dispatchEvent(new CustomEvent("pose-update", {detail: result}));
        if ((headers["X-Workout"] && sample.capturedAt-lastBuffered >= 90) ||
                (!headers["X-Workout"] && sample.capturedAt-lastHeartbeat >= 25000)) {
            browserBatch.enqueue(sample.payload, headers);
            lastBuffered = lastHeartbeat = sample.capturedAt;
        }
    }
    if (performance.now()-lastLocalLog >= 5000 || result.gap) {
        lastLocalLog = performance.now();
        console.info("Local calibration", {calibration: result.calibration.status,
            quality: result.quality_status, gap: result.gap,
            validSides: result.valid_sides, armAngle: result.arm_angle,
            failure: result.calibration.failure_reason});
    }
}

async function analyzeFrame(currentRun) {

    if (!running || currentRun !== runId) return;

    const startedAt = performance.now();
    let retryDelay = 0;

    try {

        if (!video.videoWidth || !video.videoHeight) throw new Error("攝影機沒有提供影像");
        const scale = Math.min(1, 768 / Math.max(video.videoWidth, video.videoHeight));
        const width = Math.round(video.videoWidth * scale);
        const height = Math.round(video.videoHeight * scale);
        if (canvas.width !== width) canvas.width = width;
        if (canvas.height !== height) canvas.height = height;
        ctx.drawImage(video, 0, 0, width, height);
        const body = await new Promise(resolve => canvas.toBlob(resolve, "image/jpeg", 0.8));
        if (!body) throw new Error("影像擷取失敗");

        if (!running || currentRun !== runId) return;

        pendingFrame = cameraPost("/api/analyze", {
            headers: {
                "Content-Type": "image/jpeg",
                ...window.ReverseFlyTraining.frameHeaders(),
                "X-Session-ID": sessionId
            },
            body
        }, 5000);
        const result = await pendingFrame;
        if (!running || currentRun !== runId) return;
        pendingFrame = null;
        processedCamera.src = "data:image/jpeg;base64," + result.image;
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
        failures = 0;

    } catch (error) {
        if (!running || currentRun !== runId) return;
        pendingFrame = null;
        preparationStart = null;
        if ((error.status >= 400 && error.status < 500) || failures >= BACKOFF.length) {
            stopCamera(connectionMessage(error));
            return;
        }
        retryDelay = BACKOFF[failures++];
        quality.textContent = "連線異常";
        processedCamera.hidden = true;
        window.dispatchEvent(new Event("camera-retrying"));
        showCalibration("分析中斷", "正在重新連線 " + failures + " / " + BACKOFF.length);
    } finally {

        if (running && currentRun === runId) {

            const elapsed =
                performance.now() - startedAt;

            timer = setTimeout(

                () => analyzeFrame(currentRun),

                retryDelay || Math.max(0, 100 - elapsed)
            );
        }
    }
}


// ==============================
// 7. 關閉攝影機
// ==============================

function stopCamera(reason = "", leaving = false) {
    if (!running && !opening && !stream) return;
    opening = false;
    calibrationAbort?.abort();
    calibrationAbort = null;

    running = false;

    runId++;

    calibratingRequest = false;

    preparationStart = null;

    autoCalibrationStarted = false;

    clearTimeout(timer);
    clearInterval(timer);
    timer = null;

    const oldSession = sessionId;

    sessionId = null;

    if (stream) {

        stream.getTracks().forEach(
            track => track.stop()
        );

        stream = null;
    }

    video.srcObject = null;
    if (browserPose) {
        browserPose.close();
        browserPose = null;
    }
    const stoppedBatch = browserBatch;
    browserBatch = null;
    localCalibration = null;
    canvas.width = canvas.height = 0;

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

    if (reason) {
        statusText.textContent = "攝影機已停止";
        feedback.textContent = reason;
    }
    // Release tracks immediately; drain queued samples before the final save.
    const drain = stoppedBatch ? stoppedBatch.finish({discard: leaving}) :
        (pendingFrame?.catch(() => null) ?? Promise.resolve());
    pendingFrame = null;
    let completion = closing;
    if (oldSession) {
        const token = window.ReverseFlyTraining.currentToken();
        const release = () => closeSession(oldSession, token);
        if (leaving) {
            drain.catch(() => {});
            completion = release();
        } else {
            completion = drain.finally(release);
        }
    }
    // Allow a later session to initialize even after an unconfirmed batch.
    closing = completion.catch(() => {});
    window.dispatchEvent(new CustomEvent("camera-stopped", {
        detail: {drain: completion, leaving, reason}
    }));
}

stopButton.addEventListener("click", () => stopCamera());
window.addEventListener("pagehide", () => stopCamera("", true));
