
(() => {

    // ==============================
    // 1. 讀取使用者的訓練設定
    // ==============================

    const params = new URLSearchParams(
        window.location.search
    );

    function getTrainingValue(key, defaultValue, min, max) {

        const rawValue = params.get(key);

        if (
            rawValue === null
            || rawValue.trim() === ""
        ) {
            return defaultValue;
        }

        const value = Number(rawValue);

        if (
            !Number.isInteger(value)
            || value < min
            || value > max
        ) {

            console.warn(
                "無效的訓練設定：",
                key,
                rawValue
            );

            return defaultValue;
        }

        return value;
    }


    const TARGET_SETS = getTrainingValue(
        "target_sets", 3, 1, 10
    );

    const TARGET_REPS = getTrainingValue(
        "target_reps", 12, 1, 50
    );

    const REST_SECONDS = getTrainingValue(
        "rest_seconds", 60, 0, 300
    );


    console.log("本次訓練菜單：", {

        target_sets: TARGET_SETS,

        target_reps: TARGET_REPS,

        rest_seconds: REST_SECONDS,

        total_target_reps:
            TARGET_SETS * TARGET_REPS
    });


    // ==============================
    // 2. 動作品質分析模組
    // ==============================

    const USE_TEMP_COUNTER = true;

    const motion =
        new window.ReverseFlyMotion.MotionAnalyzer();

    const motionLabels =
        window.ReverseFlyMotion.LABELS;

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

        const s = Math.max(
            0,
            Math.floor(ms / 1000)
        );

        return (

            String(
                Math.floor(s / 60)
            ).padStart(2, "0")

            + ":"

            + String(
                s % 60
            ).padStart(2, "0")

        );
    }


    // ==============================
    // 6. 確認是否可進行動作分析
    // ==============================

    function isReady() {

        return (

            calibrationPassed

            && poseUsable

            && lastPoseTime !== null

            && performance.now() - lastPoseTime
                <= MAX_GAP_MS

        );
    }


    // ==============================
    // 7. 訓練計時
    // ==============================

    function getTrainingTime() {

        return trainingElapsed + (

            trainingStartedAt === null

                ? 0

                : performance.now()
                    - trainingStartedAt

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

        $("calibration-title").textContent =
            title;

        $("calibration-message").textContent =
            message;

    }


    // ==============================
    // 10. 更新訓練介面
    // ==============================

    function render() {


        // 目前組數

        $("current-set").textContent =

            `${currentSet} / ${TARGET_SETS}`;


        // 完成次數

        $("current-reps").textContent =

            `${currentReps} / ${TARGET_REPS}`;


        // 訓練時間

        $("training-time").textContent =

            formatTime(getTrainingTime());


        // 組間休息

        $("rest-time").textContent =

            formatTime(

                Math.ceil(restRemaining / 1000)
                    * 1000

            );


        // 訓練進度

        const percent = Math.round(

            currentReps / TARGET_REPS * 100

        );

        $("training-progress").value = percent;

        $("progress-text").textContent =
            `${percent}%`;


        // 校正成功後保留成功狀態

        if (calibrationPassed) {

            $("calibration-status").textContent =
                "校正成功";

        }


        // ==========================
        // 訓練狀態
        // ==========================

        const labels = {

            idle: calibrationPassed

                ? "可以開始訓練"

                : "等待校正成功",


            active: isReady()

                ? "訓練進行中"

                : "訓練中・等待有效影像",


            paused: "已暫停",

            rest: "組間休息中",

            rest_done: "可以開始下一組",

            complete: "全部組數完成",

            finished:

                `訓練結束・完成 ${completedSets} 組、${totalReps} 下`

        };


        $("training-status").textContent =
            labels[state];


        // ==========================
        // 開始訓練按鈕
        // ==========================

        start.disabled = !(

            ["idle", "finished"].includes(state)

            && calibrationPassed

        );


        // ==========================
        // 暫停及繼續按鈕
        // ==========================

        pause.disabled = !(

            ["active", "rest", "paused"]
                .includes(state)

        );


        pause.textContent =

            state === "paused"

                ? "繼續訓練"

                : "暫停訓練";


        // ==========================
        // 下一組按鈕
        // ==========================

        next.disabled = !(

            ["rest", "rest_done"].includes(state)

            && currentSet < TARGET_SETS

        );


        // ==========================
        // 結束訓練按鈕
        // ==========================

        end.disabled =

            ["idle", "finished"].includes(state);


        // ==========================
        // 攝影機上的即時提示
        // ==========================

        if (state === "active") {


            if (!isReady()) {

                showMessage(

                    "請回到拍攝位置",

                    "目前暫停動作計數"

                );


            } else if (

                USE_TEMP_COUNTER

                && (

                    baseline === null

                    || peak === null

                )

            ) {

                showMessage(

                    "缺少校正角度資料",

                    "請重新開啟攝影機進行校正"

                );


            } else if (

                latestFeedback

                && performance.now()
                    < latestFeedback.until

            ) {


                const result = latestFeedback;


                const title =

                    result.status === "correct"

                        ? "本次動作達標"

                        : result.status === "incorrect"

                            ? "請留意動作姿勢"

                            : "動作品質暫無法判讀";


                const message = result.errors

                    .map(code =>
                        motionLabels[code] ?? code
                    )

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

                formatTime(

                    Math.ceil(
                        restRemaining / 1000
                    ) * 1000

                )

            );


        } else if (state === "rest_done") {

            showMessage(

                "休息結束",

                "準備好後請按下一組"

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

    function startTraining() {

        if (

            !calibrationPassed

            || !["idle", "finished"].includes(state)

        ) {

            return;
        }


        currentSet = 1;

        currentReps = 0;

        totalReps = 0;

        completedSets = 0;


        // 清除前一次動作紀錄

        repResults = [];

        pendingSummary = null;


        // 重設訓練時間

        trainingElapsed = 0;

        trainingStartedAt = performance.now();


        // 重設休息時間

        restRemaining = REST_SECONDS * 1000;

        restDeadline = null;

        pausedFrom = null;


        resetCycle();

        state = "active";

        render();

    }


    // ==============================
    // 12. 暫停及繼續訓練
    // ==============================

    function pauseTraining() {


        // 正式訓練時暫停

        if (state === "active") {

            stopClock();

            pausedFrom = "active";

            state = "paused";


        // 組間休息時暫停

        } else if (state === "rest") {

            restRemaining = Math.max(

                0,

                restDeadline - performance.now()

            );

            restDeadline = null;

            pausedFrom = "rest";

            state = "paused";


        // 繼續訓練

        } else if (state === "paused") {


            if (pausedFrom === "active") {

                state = "active";

                trainingStartedAt =
                    performance.now();


            } else if (pausedFrom === "rest") {

                state = "rest";

                restDeadline =

                    performance.now()

                    + restRemaining;

            }

            pausedFrom = null;

        }


        // 避免暫停前未完成的動作被計入

        resetCycle();

        render();

    }


    // ==============================
    // 13. 開始下一組
    // ==============================

    function nextSet() {

        if (

            !["rest", "rest_done"].includes(state)

            || currentSet >= TARGET_SETS

        ) {

            return;

        }


        currentSet++;

        currentReps = 0;

        restRemaining = REST_SECONDS * 1000;

        restDeadline = null;

        trainingStartedAt =
            performance.now();

        state = "active";

        resetCycle();

        render();

    }


    // ==============================
    // 14. 記錄一次完整動作
    // ==============================

    function recordRep(analysis = null) {

        if (

            state !== "active"

            || !isReady()

            || currentReps >= TARGET_REPS

        ) {

            return false;
        }


        // 本組及累積次數

        currentReps++;

        totalReps++;


        // 儲存本次動作品質分析

        const result = analysis ?? {

            status: "unreadable",

            errors: []

        };


        repResults.push({

            ...result,

            set: currentSet,

            rep: currentReps

        });


        // 即時提示顯示2.2秒

        latestFeedback = {

            ...result,

            until: performance.now() + 2200

        };


        console.log(

            "動作品質分析：",

            repResults.at(-1)

        );


        // ==========================
        // 完成本組目標
        // ==========================

        if (currentReps === TARGET_REPS) {

            completedSets++;

            stopClock();

            resetCycle();


            // 已完成最後一組

            if (currentSet === TARGET_SETS) {

                state = "complete";

                restRemaining = 0;

                restDeadline = null;


            // 進入組間休息

            } else {

                state = "rest";

                restRemaining =
                    REST_SECONDS * 1000;

                restDeadline =

                    performance.now()

                    + restRemaining;

            }

        }

        render();

        return true;

    }


    // ==============================
    // 15. 完整動作週期及品質分析
    // ==============================

    function updateCounter(frame) {

        if (

            state !== "active"

            || !isReady()

            || baseline === null

            || peak === null

        ) {

            resetCycle();

            return;

        }


        const result = motion.update(

            frame,

            baseline,

            peak

        );


        // 完成一次動作後才記錄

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


        // 目前為本機測試版本

        const localPreview =

            ["127.0.0.1", "localhost"]

                .includes(window.location.hostname)

            && window.location.port === "8000";


        if (!localPreview) {

            console.log(

                "正式成果頁面尚未串接",

                pendingSummary

            );

            return;

        }


        const params =
            new URLSearchParams(pendingSummary);


        pendingSummary = null;


        window.location.assign(

            "http://127.0.0.1:8001"

            + "/templates/summary.html?demo=1"

            + "#"

            + params.toString()

        );

    }


    // ==============================
    // 17. 結束訓練
    // ==============================

    function endTraining(
        cameraAlreadyStopped = false
    ) {

        if (

            ["idle", "finished"].includes(state)

        ) {

            return;

        }


        stopClock();

        restDeadline = null;

        pausedFrom = null;

        resetCycle();

        state = "finished";


        // ==========================
        // 統計動作品質
        // ==========================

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


        // 統計各類錯誤發生次數

        const errors = {};


        for (const rep of repResults) {

            for (const code of rep.errors) {

                errors[code] =

                    (errors[code] || 0) + 1;

            }

        }


        console.log(

            "本次完整動作分析：",

            {

                correct,

                incorrect,

                unreadable,

                errors,

                repResults

            }

        );


        // ==========================
        // 整理成果頁面的資料
        // ==========================

        pendingSummary = {

            target_sets: TARGET_SETS,

            target_reps: TARGET_REPS,

            rest_seconds: REST_SECONDS,

            completed_sets: completedSets,

            total_reps: totalReps,


            correct_reps: correct,

            incorrect_reps: incorrect,

            unreadable_reps: unreadable,


            error_rate: judged

                ? (incorrect / judged * 100)
                    .toFixed(1)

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


        // 關閉攝影機後跳轉

        if (!cameraAlreadyStopped) {

            $("stop-camera").click();

        } else {

            goToSummary();

        }

    }


    // ==============================
    // 18. 接收 camera.js 的辨識結果
    // ==============================

    window.addEventListener(

        "pose-update",

        event => {

            const r = event.detail;

            const cal = r.calibration;

            const now = performance.now();


            // ======================
            // 保留校正成功資格
            // ======================

            if (

                cal?.status === "PASSED"

                || r.training_ready === true

            ) {

                calibrationPassed = true;


                // 儲存個人校正角度

                if (

                    Number.isFinite(
                        cal?.baseline_angle
                    )

                    && Number.isFinite(
                        cal?.peak_angle
                    )

                    && cal.peak_angle
                        > cal.baseline_angle

                ) {

                    if (

                        baseline === null

                        || peak === null

                    ) {

                        baseline =
                            cal.baseline_angle;

                        peak =
                            cal.peak_angle;

                    }

                }


                // 固定分析側

                if (

                    calibratedSide === null

                    && r.selected_side

                ) {

                    calibratedSide =
                        r.selected_side;

                }

            }


            // ======================
            // 確認追蹤是否中斷
            // ======================

            if (

                lastPoseTime === null

                || now - lastPoseTime
                    > MAX_GAP_MS

            ) {

                resetCycle();

            }


            // ======================
            // 確認影像品質
            // ======================

            poseUsable =

                r.usable === true

                && r.training_ready === true

                && Number.isFinite(r.arm_angle)

                && (

                    !calibratedSide

                    || r.selected_side
                        === calibratedSide

                );


            lastPoseTime =

                poseUsable ? now : null;


            // ======================
            // 動作品質分析
            // ======================

            if (!poseUsable) {

                resetCycle();

            } else if (USE_TEMP_COUNTER) {

                updateCounter(r);

            }


            render();

        }

    );


    // ==============================
    // 19. 攝影機關閉事件
    // ==============================

    window.addEventListener(

        "camera-stopped",

        () => {


            // 清除校正資格

            calibrationPassed = false;

            poseUsable = false;

            lastPoseTime = null;

            baseline = null;

            peak = null;

            calibratedSide = null;

            resetCycle();


            // 訓練途中關閉攝影機

            if (

                !["idle", "finished"].includes(state)

            ) {

                endTraining(true);

                return;

            }


            render();


            // 訓練結束後跳轉成果頁面

            if (

                state === "finished"

                && pendingSummary !== null

            ) {

                goToSummary();

            }

        }

    );


    // ==============================
    // 20. 訓練計時及休息倒數
    // ==============================

    setInterval(

        () => {


            // 追蹤中斷時取消未完成動作

            if (!isReady()) {

                resetCycle();

            }


            // 組間休息倒數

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

            render();

        },

        200

    );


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


    next.addEventListener(

        "click",

        nextSet

    );


    end.addEventListener(

        "click",

        () => endTraining()

    );


    // ==============================
    // 22. 預留組員串接介面
    // ==============================

    window.ReverseFlyTraining = {

        recordRep,

        canAnalyze: () =>

            state === "active"

            && isReady()

    };


    // ==============================
    // 23. 初始化
    // ==============================

    render();

})();
