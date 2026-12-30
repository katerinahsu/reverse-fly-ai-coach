
(() => {

    // ==============================
    // 1. 讀取使用者的訓練設定
    // ==============================

    const params = new URLSearchParams(window.location.search);
    console.info("前端版本：auto-flow-v5-local-calibration-batch");

    function getTrainingValue(key, defaultValue, min, max) {
        const rawValue = params.get(key);

        if (rawValue === null || rawValue.trim() === "") {
            return defaultValue;
        }

        const value = Number(rawValue);

        if (!Number.isInteger(value) || value < min || value > max) {
            console.warn("無效的訓練設定：", key, rawValue);
            return defaultValue;
        }

        return value;
    }

    const TARGET_SETS = getTrainingValue("target_sets", 3, 1, 10);
    const TARGET_REPS = getTrainingValue("target_reps", 12, 1, 50);
    const REST_SECONDS = getTrainingValue("rest_seconds", 60, 0, 300);

    const rawWeight = params.get("dumbbell_weight_kg");
    const weightValue = rawWeight === null || rawWeight.trim() === ""
        ? NaN : Number(rawWeight);
    const DUMBBELL_WEIGHT_KG = Number.isFinite(weightValue)
        && weightValue >= 0 && weightValue <= 100
        && Math.abs(weightValue * 10 - Math.round(weightValue * 10)) < 1e-8
        ? weightValue : null;

    function formatKg(value) {
        return value === null ? "--" : `${Math.round(value * 10) / 10} kg`;
    }

    console.log("本次訓練菜單：", {
        target_sets: TARGET_SETS,
        target_reps: TARGET_REPS,
        rest_seconds: REST_SECONDS,
        dumbbell_weight_kg: DUMBBELL_WEIGHT_KG,
        total_target_reps: TARGET_SETS * TARGET_REPS
    });

    // ==============================
    // 2. 動作品質分析模組
    // ==============================

    let token, part = 0, saving = false;
    let torsoReady = false;
    let clock = null;
    let retrying = false;
    let notice = "";
    let leaving = false;
    function frameHeaders() {
        return ["active","preparing"].includes(state) && !saving ? {
            "X-Calibration": state === "preparing" ? "1" : "0",
            "X-Workout": token, "X-Set": String(currentSet), "X-Part": String(part),
            "X-Target-Reps": String(TARGET_REPS)
        } : {};
    }

    const motionLabels = {
        low_raise: "手臂抬舉幅度不足",
        elbow_too_bent: "手肘彎曲過多",
        elbow_too_straight: "手肘過度伸直"
    };

    let repResults = [];
    let latestFeedback = null;

    const MAX_GAP_MS = 500;

    // ==============================
    // 3. 取得 HTML 元件
    // ==============================

    const $ = id => document.getElementById(id);

    const start = $("start-training");
    const pause = $("pause-training");
    const next = $("next-set");
    const end = $("end-training");

    // ==============================
    // 4. 訓練狀態
    // ==============================

    let state = "idle";
    let pausedFrom = null;

    // 預備倒數：校正成功後由計時器直接啟動訓練
    const PREPARE_MS = 5000;
    let prepareDeadline = 0;
    let hasStarted = false;

    function beginPreparation(delay = PREPARE_MS) {
        trainingStartedAt = null;
        torsoReady = false;
        prepareDeadline = performance.now() + delay;
        resetCycle();
        state = "preparing";
    }

    function activateTraining(now) {
        resetCycle();
        hasStarted = true;
        trainingStartedAt = now;
        state = "active";
        console.info("正式開始第 " + currentSet + " 組");
    }

    let currentSet = 0;
    let currentReps = 0;
    let totalReps = 0;
    let completedSets = 0;



    // 校正狀態

    let calibrationPassed = false;
    let poseUsable = false;
    let lastPoseTime = null;

    // 個人校正角度

    let baseline = null;
    let peak = null;
    let calibratedSide = null;

    // 訓練時間

    let trainingElapsed = 0;
    let trainingStartedAt = null;

    // 組間休息

    let restRemaining = REST_SECONDS * 1000;
    let restDeadline = null;

    // ==============================
    // 5. 時間格式轉換
    // ==============================

    function formatTime(ms) {

        const s = Math.max(0, Math.floor(ms / 1000));

        return (
            String(Math.floor(s / 60)).padStart(2, "0")
            + ":"
            + String(s % 60).padStart(2, "0")
        );
    }

    // ==============================
    // 6. 確認是否可進行動作分析
    // ==============================

    function isReady() {

        return (
            calibrationPassed &&
            poseUsable &&
            lastPoseTime !== null &&
            performance.now() - lastPoseTime <= MAX_GAP_MS
        );
    }

    // ==============================
    // 7. 訓練計時
    // ==============================

    function getTrainingTime() {

        return trainingElapsed + (
            trainingStartedAt === null
                ? 0
                : performance.now() - trainingStartedAt
        );
    }

    function stopClock() {
        trainingElapsed = getTrainingTime();
        trainingStartedAt = null;
    }

    // ==============================
    // 8. 重設動作分析週期
    // ==============================

    function resetCycle() {

        latestFeedback = null;
    }

    // ==============================
    // 9. 顯示攝影機上的提示
    // ==============================

    function showMessage(title, message) {

        $("calibration-banner").hidden = false;
        $("calibration-title").textContent = title;
        $("calibration-message").textContent = message;
    }

    // ==============================
    // 10. 更新訓練介面
    // ==============================

    function render() {
        const weightDisplay = $("dumbbell-weight-display");
        const volumeDisplay = $("training-volume-display");
        if (weightDisplay) weightDisplay.textContent = formatKg(DUMBBELL_WEIGHT_KG);
        if (volumeDisplay) volumeDisplay.textContent = formatKg(
            DUMBBELL_WEIGHT_KG === null ? null : DUMBBELL_WEIGHT_KG * 2 * totalReps
        );

        $("current-set").textContent =
            `${currentSet} / ${TARGET_SETS}`;

        $("current-reps").textContent =
            `${currentReps} / ${TARGET_REPS}`;

        $("training-time").textContent =
            formatTime(getTrainingTime());

        $("rest-time").textContent =
            formatTime(Math.ceil(restRemaining / 1000) * 1000);

        const percent =
            Math.round(currentReps / TARGET_REPS * 100);

        $("training-progress").value = percent;
        $("progress-text").textContent = `${percent}%`;

        if (calibrationPassed) {
            $("calibration-status").textContent = "校正成功";
        }

        const labels = {
            saving: "正在儲存",
            save_failed: "儲存未確認，請重試",

            idle: "請按開始訓練",
            calibrating: "校正中・尚未計數",
            starting: "正在啟動分析・尚未計數",

            preparing: "準備訓練中・尚未計數",

            active: isReady()
                ? "訓練進行中"
                : "訓練中・等待有效影像",

            paused: "已暫停",

            rest: "組間休息中",

            rest_done: "休息結束・即將開始下一組",

            complete: "全部組數完成",

            finished:
                `訓練結束・完成 ${completedSets} 組、${totalReps} 下`
        };

        $("training-status").textContent = labels[state];

        // 開始訓練按鈕

        start.disabled = !["idle", "finished"].includes(state) ||
            saving;
        start.textContent = state === "calibrating" ? "自動校正中" : "開始訓練";
        $("start-camera").disabled = start.disabled;
        end.textContent = state === "save_failed" ? "重試儲存" : "結束訓練";

        // 暫停及繼續按鈕

        pause.disabled = !(
            ["active", "rest", "paused"].includes(state)
        );

        pause.textContent =
            state === "paused"
                ? "繼續訓練"
                : "暫停訓練";

        // 下一組按鈕

        next.disabled = true;
        next.textContent = "自動下一組";

        // 結束訓練按鈕

        end.disabled = ["idle", "finished"].includes(state);
        if (notice) {
            $("training-status").textContent = notice;
            return;
        }
        if (retrying) {
            $("training-status").textContent = "後端連線中斷，正在重試";
            pause.disabled = true;
            return;
        }
        if (saving) {
            end.disabled = pause.disabled = true;
            $("training-status").textContent = "正在儲存訓練…";
        }

        // 攝影機上的即時提示

        if (state === "preparing") {
            const remaining = Math.max(0, Math.ceil((prepareDeadline - performance.now()) / 1000));
            showMessage(
                remaining > 0 ? `準備訓練・${remaining} 秒` : "等待軀幹校正",
                torsoReady ? "軀幹校正完成" : "雙臂自然垂下，保持俯身穩定 2 秒，肩髖需入鏡"
            );
        } else if (state === "starting") {
            showMessage("正在啟動分析", "請維持起始姿勢，尚未開始計數");
        } else if (state === "active") {

            if (!isReady()) {

                showMessage(
                    "請回到拍攝位置",
                    "目前暫停動作計數"
                );

            } else if (
                latestFeedback &&
                performance.now() < latestFeedback.until
            ) {

                const result = latestFeedback;

                const title =
                    result.status === "correct"
                        ? "本次動作達標"
                        : result.status === "incorrect"
                            ? "請留意動作姿勢"
                            : "動作品質暫無法判讀";

                const message = result.notes?.join("、") ||
                    result.errors
                        .map(code => motionLabels[code] ?? code)
                        .join("、")
                    || `第 ${currentSet} 組・${currentReps} / ${TARGET_REPS} 下`;

                showMessage(result.rep_score == null ? (result.grade ?? title) : result.grade+" · "+result.rep_score+" 分", message);

            } else {

                showMessage(
                    "訓練進行中",
                    `第 ${currentSet} 組・${currentReps} / ${TARGET_REPS} 下`
                );
            }

        } else if (state === "paused") {

            showMessage(
                "訓練已暫停",
                "按繼續訓練即可恢復"
            );

        } else if (state === "rest") {

            showMessage(
                "組間休息",
                formatTime(Math.ceil(restRemaining / 1000) * 1000)
            );

        } else if (state === "rest_done") {

            showMessage(
                "休息結束",
                "即將自動開始下一組"
            );

        } else if (state === "complete") {

            showMessage(
                "已完成全部組數！",
                "請按結束訓練"
            );
        }
    }

    // ==============================
    // 11. 開始正式訓練
    // ==============================

    // 一次操作即可開啟攝影機並進入自動校正流程。
    function armCalibration() {
        if (!["idle", "finished"].includes(state) || saving) return false;
        token = crypto.randomUUID();
        notice = "";
        retrying = false;
        if (clock === null) clock = setInterval(tick, 200);
        part = 0;
        currentSet = 1;
        currentReps = 0;
        totalReps = 0;
        completedSets = 0;
        repResults = [];

        trainingElapsed = 0;
        trainingStartedAt = null;
        restRemaining = REST_SECONDS * 1000;
        restDeadline = null;
        pausedFrom = null;
        hasStarted = false;

        resetCycle();
        state = "calibrating";
        render();
        return true;
    }

    function startTraining() {
        if (!armCalibration()) return;
        startCamera();
    }

    function beginFirstSet(now) {
        if (state === "preparing") activateTraining(now);
    }

    function pauseTraining() {
        if (saving) return;
        part++;
        if (state === "active") {

            stopClock();

            pausedFrom = "active";
            state = "paused";

        } else if (state === "rest") {

            restRemaining = Math.max(
                0,
                restDeadline - performance.now()
            );

            restDeadline = null;
            pausedFrom = "rest";
            state = "paused";

        } else if (state === "paused") {

            if (pausedFrom === "active") {

                state = "active";
                trainingStartedAt = performance.now();

            } else if (pausedFrom === "rest") {

                state = "rest";
                restDeadline =
                    performance.now() + restRemaining;
            }

            pausedFrom = null;
        }

        resetCycle();

        render();
    }

    // ==============================
    // 13. 開始下一組
    // ==============================

    function nextSet(now) {
        if (state !== "rest_done" || currentSet >= TARGET_SETS) return;
        currentSet++;
        currentReps = 0;
        restRemaining = REST_SECONDS * 1000;
        restDeadline = null;
        beginPreparation();
        render();
    }

    // ==============================
    // 14. 記錄一次完整動作
    // ==============================

    function recordRep(analysis = null) {

        if (
            state !== "active" ||

            currentReps >= TARGET_REPS
        ) {
            return false;
        }

        currentReps++;
        totalReps++;

        const result = analysis ?? {
            status: "unreadable",
            errors: []
        };

        repResults.push({
            ...result,
            set: currentSet,
            rep: currentReps
        });

        latestFeedback = {
            ...result,
            until: performance.now() + 2200
        };

        console.log(
            "動作品質分析：",
            repResults.at(-1)
        );

        // 完成本組目標

        if (currentReps === TARGET_REPS) {

            completedSets++;

            stopClock();

            resetCycle();

            if (currentSet === TARGET_SETS) {

                state = "complete";

                restRemaining = 0;
                restDeadline = null;

            } else {

                state = "rest";

                restRemaining = REST_SECONDS * 1000;

                restDeadline =
                    performance.now() + restRemaining;
            }
        }

        render();

        return true;
    }

    // ==============================
    // Save only server-calculated measurements. Repeating finish is idempotent.
    async function endTraining({drain, reason = ""} = {}) {
        if (saving || ["idle", "finished"].includes(state)) return;
        saving = true;
        stopClock();
        state = "saving";
        notice = "";
        render();
        const controller = new AbortController();
        let deadline;
        try {
            if (drain && !leaving) {
                try { await drain; }
                catch (error) {
                    // Never silently present a partially acknowledged workout as complete.
                    throw new Error("部分分析資料未確認；重試儲存只會保留後端已收到的資料", {cause: error});
                }
            }
            deadline = setTimeout(() => controller.abort(), 10000);
            const report = await window.ReverseFlyAPI.request(
                "/api/live/" + token + "/finish", "POST", {
                    target_sets: TARGET_SETS, target_reps: TARGET_REPS,
                    rest_seconds: REST_SECONDS, dumbbell_weight_kg: DUMBBELL_WEIGHT_KG,
                    training_seconds: Math.round(trainingElapsed / 1000)
                }, {signal: controller.signal, keepalive: true});
            if (!Number.isInteger(report.session_id) || report.session_id < 1) {
                throw new Error("未取得訓練紀錄編號");
            }
            state = "finished";
            if (!leaving) location.assign("/summary?id=" + report.session_id);
        } catch (error) {
            const empty = error.status === 409 && [
                "no_frames", "no_valid_pose", "no_completed_reps", "incomplete_motion"
            ].includes(error.code);
            if (empty) {
                hasStarted = false;
                state = "idle";
                notice = totalReps ? "後端找不到已計次資料，請先檢查歷史紀錄" : error.message;
            } else {
                // A lost response may already have committed. Only retry with the same token.
                state = "save_failed";
                notice = error.status === 401 ? "登入失效，請重新登入並檢查歷史紀錄"
                    : controller.signal.aborted ? "儲存逾時，請重試儲存"
                    : error.status >= 500 ? "後端服務異常，請稍後重試儲存"
                    : error.cause ? error.message
                    : "儲存結果未確認，請恢復連線後重試儲存";
            }
            $("feedback").textContent = [reason, notice].filter(Boolean).join("。");
        } finally {
            clearTimeout(deadline);
            saving = false;
            render();
        }
    }

    // Network results must not refresh local pose freshness or the calibration timer.
    window.addEventListener("browser-batch-result", event => {
        if (saving || clock === null) return;
        const {result: r, group, calibrating} = event.detail;
        if (group !== currentSet) return;
        if (state === "preparing" && calibrating) torsoReady = r.torso_ready === true;
        if (state === "active" && !calibrating && Array.isArray(r.reps)) {
            for (const rep of r.reps.slice(currentReps)) {
                if (rep.set_number === currentSet) recordRep(rep);
            }
        }
        render();
    });

    window.addEventListener("camera-retrying", () => {
        retrying = true;
        poseUsable = false;
        lastPoseTime = null;
        render();
    });

    // 離開頁面前提醒尚未儲存的訓練
    $("home-link")?.addEventListener("click", event => {
        const unsaved = saving || (hasStarted && !["idle", "finished"].includes(state));
        if (unsaved && !confirm("本次訓練尚未儲存，確定要離開嗎？要儲存請先按「結束訓練」。")) {
            event.preventDefault();
        }
    });

    // 18. 接收 camera.js 辨識結果
    // ==============================

    window.addEventListener("pose-update", event => {

        if (saving || clock === null) return;
        retrying = false;
        const r = event.detail;
        const cal = r.calibration;
        const now = performance.now();

        // 保留校正成功資格

        if (
            cal?.status === "PASSED" ||
            r.training_ready === true
        ) {

            calibrationPassed = true;

            if (
                Number.isFinite(cal?.baseline_angle) &&
                Number.isFinite(cal?.peak_angle) &&
                cal.peak_angle > cal.baseline_angle
            ) {

                if (baseline === null || peak === null) {

                    baseline = cal.baseline_angle;
                    peak = cal.peak_angle;
                }
            }

            if (
                calibratedSide === null &&
                r.selected_side
            ) {

                calibratedSide = r.selected_side;
            }
        }

        // 確認追蹤是否中斷

        if (
            lastPoseTime === null ||
            now - lastPoseTime > MAX_GAP_MS
        ) {

            resetCycle();
        }

        // 確認影像品質

        poseUsable = state === "active" && Array.isArray(r.reps)
            ? r.bilateral_ready !== false && r.detected === true
            : r.usable === true &&
            r.training_ready === true &&
            Number.isFinite(r.arm_angle) &&
            (
                !calibratedSide ||
                r.selected_side === calibratedSide
            );

        lastPoseTime = poseUsable ? now : null;

        if (state === "calibrating" && cal?.status === "PASSED" && isReady() &&
            Number.isFinite(baseline) && Number.isFinite(peak) && peak > baseline) {
            beginPreparation();
        }

        if (state === "preparing" && r.calibration_set === currentSet) torsoReady = r.torso_ready === true;
        if (["preparing", "starting", "rest", "rest_done"].includes(state)) {
            render();
            return;
        }

        if (state === "active" && Array.isArray(r.reps)) {
            for (const rep of r.reps.slice(currentReps)) {
                if (rep.set_number === currentSet) recordRep(rep);
            }
        }

        render();
    });

    // ==============================
    // 19. 攝影機關閉事件
    // ==============================

    window.addEventListener("camera-stopped", event => {
        clearInterval(clock);
        clock = null;
        retrying = false;
        leaving = event.detail.leaving;
        notice = event.detail.reason;

        calibrationPassed = false;
        poseUsable = false;
        lastPoseTime = null;

        baseline = null;
        peak = null;
        calibratedSide = null;

        resetCycle();

        if (!hasStarted &&
            ["calibrating", "preparing", "starting"].includes(state)) {
            state = "idle";
            render();
            return;
        }

        if (!["idle", "finished"].includes(state)) {

            endTraining(event.detail);

            return;
        }

        render();

    });

    // ==============================
    // 20. 訓練計時及休息倒數
    // ==============================

    function tick() {
        const now = performance.now();

        if (!isReady()) {
            resetCycle();
        }

        if (state === "rest") {

            restRemaining = Math.max(
                0,
                restDeadline - performance.now()
            );

            if (restRemaining === 0) {

                restDeadline = null;
                state = "rest_done";
            }
        }

        // 校正影格不計次。
        if (state === "preparing" && !retrying && torsoReady && now >= prepareDeadline && (!useBrowserPose || isReady())) {
            beginFirstSet(now);
        } else if (state === "rest_done") {
            nextSet(now);
        }

        render();

    }

    // ==============================
    // 21. 訓練按鈕事件
    // ==============================

    start.addEventListener(
        "click",
        startTraining
    );

    pause.addEventListener(
        "click",
        pauseTraining
    );

    // 原本的開啟攝影機按鈕也會進入相同的自動訓練流程。
    $("start-camera").addEventListener("click", startTraining);
    window.addEventListener("pagehide", () => { leaving = true; });
    window.addEventListener("pageshow", () => { leaving = false; });

    end.addEventListener(
        "click",
        () => state === "save_failed" ? endTraining() : stopCamera()
    );

    // ==============================
    // 22. 串接介面
    // ==============================

    window.ReverseFlyTraining = {

        frameHeaders,
        currentToken: () => token,
        canAnalyze: () =>
            state === "active" && isReady()
    };

    // ==============================
    // 23. 初始化
    // ==============================

    render();

})();
