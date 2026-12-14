
(() => {

    // ==============================
    // 1. 讀取使用者的訓練設定
    // ==============================

    const params = new URLSearchParams(window.location.search);
    console.info("前端版本：auto-flow-v4-timer");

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

    const BACKEND_TEST = params.get("backend_test") === "1";
    const USE_TEMP_COUNTER = !BACKEND_TEST;

    let backendSession = null;
    let backendStarting = false;
    let backendEnding = false;
    let backendPending = null;
    let backendFailed = false;
    let backendLastFrame = -1;

    function backendError(error) {
        backendFailed = true;

        console.error("正式動作分析失敗：", error);

        alert(
            "正式動作分析已暫停，請結束本次測試：" +
            error.message
        );
    }

    function sendBackendFrame(frame) {

        if (
            state !== "active" ||
            backendSession === null ||
            backendStarting ||
            backendEnding ||
            backendFailed ||
            backendPending ||
            currentReps >= TARGET_REPS
        ) {
            return;
        }

        if (
            !Number.isInteger(frame.frame_id) ||
            frame.frame_id < 0 ||
            frame.frame_id <= backendLastFrame ||
            !Array.isArray(frame.landmarks) ||
            frame.landmarks.length !== 33
        ) {
            return;
        }

        backendLastFrame = frame.frame_id;

        backendPending = Promise.resolve()
            .then(async () => {

                const response =
                    await window.ReverseFlyAPI.workout.analyze(
                        backendSession,
                        frame
                    );

                const a = response.analysis;

                if (!a || !Number.isInteger(a.count)) {
                    throw new Error("後端回傳格式錯誤");
                }

                if (!a.completed_rep) {

                    if (a.count !== totalReps) {
                        throw new Error("前後端計數不同步");
                    }

                    return;
                }

                const rep = a.rep_result;

                if (
                    a.count !== totalReps + 1 ||
                    a.saved_rep_id == null ||
                    !rep ||
                    !["correct", "incorrect", "unreadable"].includes(rep.status) ||
                    !Array.isArray(rep.errors)
                ) {
                    throw new Error("動作結果或儲存狀態異常");
                }

                if (!recordRep(rep)) {
                    throw new Error("畫面無法接收已儲存動作");
                }

                console.log(
                    "正式後端動作：",
                    a.count,
                    rep,
                    a.saved_rep_id
                );

            })
            .catch(backendError)
            .finally(() => {
                backendPending = null;
            });
    }

    const motion =
        new window.ReverseFlyMotion.MotionAnalyzer();

    const motionLabels = {
        ...window.ReverseFlyMotion.LABELS,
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

    let pendingSummary = null;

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
        motion.reset();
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
            backendStarting || backendEnding || backendSession !== null;
        start.textContent = state === "calibrating" ? "自動校正中" : "開始訓練";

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

        end.disabled =
            ["idle", "finished"].includes(state) ||
            (!hasStarted && $("stop-camera").disabled);

        // 正式後端測試模式

        if (BACKEND_TEST) {

            start.disabled =
                start.disabled ||
                backendStarting ||
                backendEnding;

            pause.disabled = true;

            end.disabled =
                end.disabled || backendEnding || backendStarting;

            if (backendStarting) {

                $("training-status").textContent =
                    "正在建立後端訓練";

            } else if (backendEnding) {

                $("training-status").textContent =
                    "正在結束後端分析";

            } else if (backendFailed) {

                $("training-status").textContent =
                    "後端分析異常，請結束測試";
            }
        }

        // 攝影機上的即時提示

        if (state === "preparing") {
            const remaining = Math.max(0, Math.ceil((prepareDeadline - performance.now()) / 1000));
            showMessage(
                remaining > 0 ? `準備訓練・${remaining} 秒` : "即將開始訓練",
                remaining > 0 ? "倒數期間不計數" : "正在啟動訓練"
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
                USE_TEMP_COUNTER &&
                (baseline === null || peak === null)
            ) {

                showMessage(
                    "缺少校正角度資料",
                    "請重新開啟攝影機進行校正"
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

                const message =
                    result.errors
                        .map(code => motionLabels[code] ?? code)
                        .join("、")
                    || `第 ${currentSet} 組・${currentReps} / ${TARGET_REPS} 下`;

                showMessage(title, message);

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
        if (!["idle", "finished"].includes(state) || backendStarting ||
            backendEnding || backendSession !== null) return false;
        currentSet = 1;
        currentReps = 0;
        totalReps = 0;
        completedSets = 0;
        repResults = [];
        pendingSummary = null;
        trainingElapsed = 0;
        trainingStartedAt = null;
        restRemaining = REST_SECONDS * 1000;
        restDeadline = null;
        pausedFrom = null;
        hasStarted = false;
        backendFailed = false;
        backendLastFrame = -1;
        resetCycle();
        state = "calibrating";
        render();
        return true;
    }

    function startTraining() {
        if (!armCalibration()) return;
        $("start-camera").click();
    }

    async function beginFirstSet(now) {
        if (state !== "preparing" || backendStarting || backendEnding || backendFailed) return;
        if (!BACKEND_TEST || backendSession !== null) {
            activateTraining(now);
            return;
        }

        // 倒數結束後建立正式後端 Session。
        state = "starting";
        backendStarting = true;
        render();
        try {
            const workout = await window.ReverseFlyAPI.workout.create();
            if (!Number.isInteger(workout.session_id)) throw new Error("缺少訓練 Session ID");
            if (state !== "starting" || !calibrationPassed) return;
            await window.ReverseFlyAPI.workout.start(workout.session_id);
            backendSession = workout.session_id;
            if (state !== "starting" || !calibrationPassed) {
                await window.ReverseFlyAPI.workout.stop(backendSession);
                backendSession = null;
                return;
            }
            console.log("正式後端訓練已開始：", backendSession);
            // API 啟動完成即可進入訓練，不再等待額外姿勢穩定。
            activateTraining(performance.now());
        } catch (error) {
            backendError(error);
            if (state === "starting") state = "preparing";
        } finally {
            backendStarting = false;
            render();
        }
    }

    // ==============================
    // 12. 暫停及繼續訓練
    // ==============================

    function pauseTraining() {

        if (BACKEND_TEST) return;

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
        if (BACKEND_TEST && (backendSession === null || backendStarting ||
            backendEnding || backendPending || backendFailed)) return;
        currentSet++;
        currentReps = 0;
        restRemaining = REST_SECONDS * 1000;
        restDeadline = null;
        activateTraining(now);
        render();
    }

    // ==============================
    // 14. 記錄一次完整動作
    // ==============================

    function recordRep(analysis = null) {

        if (
            state !== "active" ||
            (!BACKEND_TEST && !isReady()) ||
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
    // 15. 原本前端動作分析
    // ==============================

    function updateCounter(frame) {

        if (
            state !== "active" ||
            !isReady() ||
            baseline === null ||
            peak === null
        ) {

            resetCycle();

            return;
        }

        const result = motion.update(
            frame,
            baseline,
            peak
        );

        if (result) {
            recordRep(result);
        }
    }

    // ==============================
    // 16. 跳轉至成果頁面
    // ==============================

    function goToSummary() {

        if (pendingSummary === null) {
            return;
        }

        const isLocal = ["127.0.0.1", "localhost"].includes(window.location.hostname);
        const isIntegration = isLocal && ["8002", "8003"].includes(window.location.port);
        const isDemo = isLocal && window.location.port === "8000" && !BACKEND_TEST;
        if (!isIntegration && !isDemo) {
            console.log("正式成果頁面尚未串接", pendingSummary);
            return;
        }

        // 本機成果預覽：網址片段不是正式資料庫紀錄。
        const resultParams = new URLSearchParams(pendingSummary);
        const destination = isIntegration
            ? "/summary?preview=1"
            : "http://127.0.0.1:8001/templates/summary.html?demo=1";
        pendingSummary = null;
        window.location.assign(destination + "#" + resultParams.toString());
    }

    // ==============================
    // 17. 結束訓練
    // ==============================

    async function endTraining(cameraAlreadyStopped = false) {

        if (["idle", "finished"].includes(state)) {
            return;
        }

        if (backendStarting) return;
        if (!hasStarted && backendSession === null) {
            state = "idle";
            if (!cameraAlreadyStopped) $("stop-camera").click();
            render();
            return;
        }

        if (BACKEND_TEST) {

            if (backendEnding) return;

            backendEnding = true;

            render();

            try {

                if (backendPending) {
                    await backendPending;
                }

                if (backendSession !== null) {

                    await window.ReverseFlyAPI.workout.stop(
                        backendSession
                    );

                    console.log(
                        "正式後端分析已結束：",
                        backendSession
                    );

                    backendSession = null;
                }

            } catch (error) {

                backendError(error);

                return;

            } finally {

                backendEnding = false;

                render();
            }
        }

        stopClock();
        restDeadline = null;
        pausedFrom = null;

        resetCycle();

        state = "finished";

        // 統計動作品質

        const correct = repResults.filter(
            r => r.status === "correct"
        ).length;

        const incorrect = repResults.filter(
            r => r.status === "incorrect"
        ).length;

        const unreadable = repResults.filter(
            r => r.status === "unreadable"
        ).length;

        const judged = correct + incorrect;

        const errors = {};

        for (const rep of repResults) {

            for (const code of rep.errors) {

                errors[code] =
                    (errors[code] || 0) + 1;
            }
        }

        console.log("本次完整動作分析：", {
            correct,
            incorrect,
            unreadable,
            errors,
            repResults
        });

        // 整理成果頁面資料

        pendingSummary = {

            target_sets: TARGET_SETS,

            target_reps: TARGET_REPS,

            rest_seconds: REST_SECONDS,

            dumbbell_weight_kg: DUMBBELL_WEIGHT_KG === null ? "" : DUMBBELL_WEIGHT_KG,
            completed_sets: completedSets,

            total_reps: totalReps,
            analysis_source: BACKEND_TEST ? "backend_test" : "frontend_test",
            analysis_failed: BACKEND_TEST && backendFailed ? "1" : "0",

            correct_reps: correct,

            incorrect_reps: incorrect,

            unreadable_reps: unreadable,

            error_rate: judged
                ? (incorrect / judged * 100).toFixed(1)
                : "",

            error_counts: JSON.stringify(errors),

            training_seconds: Math.floor(
                trainingElapsed / 1000
            )
        };

        console.log(
            "本次訓練結果：",
            pendingSummary
        );

        render();

        if (!cameraAlreadyStopped) {

            $("stop-camera").click();

        } else {

            goToSummary();
        }
    }

    // ==============================
    // 18. 接收 camera.js 辨識結果
    // ==============================

    window.addEventListener("pose-update", event => {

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

        poseUsable =
            r.usable === true &&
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

        if (["preparing", "starting", "rest", "rest_done"].includes(state)) {
            render();
            return;
        }

        // 原本的前端分析

        if (!poseUsable) {

            resetCycle();

        } else if (USE_TEMP_COUNTER) {

            updateCounter(r);
        }

        // 正式後端分析

        if (BACKEND_TEST) {
            sendBackendFrame(r);
        }

        render();
    });

    // ==============================
    // 19. 攝影機關閉事件
    // ==============================

    window.addEventListener("camera-stopped", () => {

        calibrationPassed = false;
        poseUsable = false;
        lastPoseTime = null;

        baseline = null;
        peak = null;
        calibratedSide = null;

        resetCycle();

        if (!hasStarted && (backendSession === null || backendStarting) &&
            ["calibrating", "preparing", "starting"].includes(state)) {
            state = "idle";
            render();
            return;
        }

        if (!["idle", "finished"].includes(state)) {

            endTraining(true);

            return;
        }

        render();

        if (
            state === "finished" &&
            pendingSummary !== null
        ) {

            goToSummary();
        }
    });

    // ==============================
    // 20. 訓練計時及休息倒數
    // ==============================

    setInterval(() => {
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

        // 狀態轉換由時間觸發，不依賴新的影格或姿勢穩定。
        if (state === "preparing" && now >= prepareDeadline) {
            beginFirstSet(now);
        } else if (state === "rest_done") {
            nextSet(now);
        }

        render();

    }, 200);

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
    $("start-camera").addEventListener("click", armCalibration);

    end.addEventListener(
        "click",
        () => endTraining()
    );

    // ==============================
    // 22. 串接介面
    // ==============================

    window.ReverseFlyTraining = {

        recordRep:
            BACKEND_TEST ? () => false : recordRep,

        canAnalyze: () =>
            state === "active" && isReady()
    };

    // ==============================
    // 23. 初始化
    // ==============================

    render();

})();
