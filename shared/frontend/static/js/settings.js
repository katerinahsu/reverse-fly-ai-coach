
(() => {

    const API = window.ReverseFlyAPI;

    const $ = id => document.getElementById(id);

    const setsInput = $("target-sets");
    const repsInput = $("target-reps");
    const restInput = $("rest-seconds");
    const weightInput = $("dumbbell-weight");

    function validWeight(value) {
        return Number.isFinite(value) && value >= 0 && value <= 100
            && Math.abs(value * 10 - Math.round(value * 10)) < 1e-8;
    }

    function kg(value) {
        return `${Math.round(value * 10) / 10} kg`;
    }

    let previousRecord = null;
    let bestRecord = null;


    // ==============================
    // 1. 展示用歷史紀錄
    // ==============================

    const demoPrevious = {
        training_date: "2026/12/08",
        target_sets: 3,
        target_reps: 12,
        rest_seconds: 60,
        total_reps: 36,
        training_seconds: 272,
        error_rate: 20
    };

    const demoBest = {
        training_date: "2026/12/06",
        target_sets: 4,
        target_reps: 12,
        rest_seconds: 60,
        total_reps: 48,
        training_seconds: 378,
        error_rate: 10
    };


    // ==============================
    // 2. 時間格式轉換
    // ==============================

    function formatTime(seconds) {

        if (!Number.isFinite(seconds)) {
            return "--";
        }

        const minutes = Math.floor(seconds / 60);
        const remainder = seconds % 60;

        return (
            String(minutes).padStart(2, "0")
            + ":"
            + String(remainder).padStart(2, "0")
        );
    }


    // ==============================
    // 3. 顯示提示訊息
    // ==============================

    function showMessage(text) {

        const message = $("settings-message");

        message.textContent = text;
        message.hidden = false;
    }


    // ==============================
    // 4. 檢查訓練菜單
    // ==============================

    function validNumber(value, min, max) {

        return (
            Number.isInteger(value)
            && value >= min
            && value <= max
        );
    }

    function validMenu(record) {

        return (
            record !== null
            && typeof record === "object"
            && validNumber(record.target_sets, 1, 10)
            && validNumber(record.target_reps, 1, 50)
            && validNumber(record.rest_seconds, 0, 300)
        );
    }


    // ==============================
    // 5. 顯示歷史紀錄
    // ==============================

    function displayRecord(elementId, record) {

        const container = $(elementId);

        container.replaceChildren();

        if (!record) {

            container.textContent = "尚無即時訓練紀錄（影片分析不列入菜單）";

            return;
        }

        const date = document.createElement("p");

        date.className = "record-date";

        date.textContent =
            record.training_date ?? "--";

        container.appendChild(date);


        const withUnit = (value, unit) =>
            Number.isFinite(value)
                ? `${value} ${unit}`
                : "--";


        const rows = [

            [
                "訓練組數",
                withUnit(record.target_sets, "組")
            ],

            [
                "每組次數",
                withUnit(record.target_reps, "下")
            ],

            [
                "組間休息",
                withUnit(record.rest_seconds, "秒")
            ],

            [
                "單手啞鈴重量",
                validWeight(record.dumbbell_weight_kg)
                    ? kg(record.dumbbell_weight_kg) : "--"
            ],

            [
                "實際完成",
                withUnit(record.total_reps, "下")
            ],

            [
                "訓練時間",
                formatTime(record.training_seconds)
            ],

            [
                "錯誤率",
                withUnit(record.error_rate, "%")
            ]
        ];


        rows.forEach(([label, value]) => {

            const row = document.createElement("div");

            row.className = "record-row";

            const name = document.createElement("span");

            name.textContent = label;

            const number = document.createElement("strong");

            number.textContent = value;

            row.append(name, number);

            container.appendChild(row);
        });
    }


    // ==============================
    // 6. 載入歷史紀錄
    // ==============================

    async function loadRecords() {

        if (API.DEMO_MODE) {

            $("demo-notice").hidden = false;

            previousRecord = demoPrevious;

            bestRecord = demoBest;

        } else {

            try {

                // 暫定 API，等待組員確認

                const result = await API.request(
                    "/api/training/presets"
                );

                previousRecord = result.previous ?? null;

                bestRecord = result.best ?? null;

            } catch (error) {

                if (error.status === 401) {

                    window.location.href =
                        API.pageURL("login");

                    return;
                }

                $("previous-record").textContent =
                    "無法載入紀錄";

                $("best-record").textContent =
                    "無法載入紀錄";

                showMessage(
                    "無法取得歷史紀錄，仍可自行設定菜單。"
                );

                return;
            }
        }

        displayRecord(
            "previous-record",
            previousRecord
        );

        displayRecord(
            "best-record",
            bestRecord
        );

        $("apply-previous").disabled =
            !validMenu(previousRecord);

        $("apply-best").disabled =
            !validMenu(bestRecord);
    }


    // ==============================
    // 7. 取得本次訓練設定
    // ==============================

    function getSettings() {

        return {

            target_sets: setsInput.valueAsNumber,

            target_reps: repsInput.valueAsNumber,

            rest_seconds: restInput.valueAsNumber,
            dumbbell_weight_kg: weightInput.valueAsNumber
        };
    }


    // ==============================
    // 8. 更新訓練概覽
    // ==============================

    function updateOverview() {

        const settings = getSettings();
        const weight = settings.dumbbell_weight_kg;
        $("total-weight").textContent = validWeight(weight) ? kg(weight * 2) : "--";
        $("planned-volume").textContent = "--";

        if (!validMenu(settings)) {

            $("total-reps").textContent = "--";

            $("total-rest").textContent = "--";

            return;
        }


        // 總動作次數 = 組數 × 每組次數

        const totalReps =
            settings.target_sets
            * settings.target_reps;


        // 最後一組完成後不需要再休息

        const totalRest =

            (settings.target_sets - 1)

            * settings.rest_seconds;


        const minutes = Math.floor(totalRest / 60);

        const seconds = totalRest % 60;


        $("total-reps").textContent =
            `${totalReps} 下`;
        if (validWeight(weight)) {
            $("planned-volume").textContent = kg(weight * 2 * totalReps);
        }

        $("total-rest").textContent =
            `${minutes} 分 ${seconds} 秒`;
    }


    // ==============================
    // 9. 一鍵套用歷史菜單
    // ==============================

    function applyRecord(record) {

        if (!validMenu(record)) {
            return;
        }

        setsInput.value = record.target_sets;

        repsInput.value = record.target_reps;

        restInput.value = record.rest_seconds;

        updateOverview();

        // 舊紀錄缺少重量時，要求使用者重新輸入，不假設為徒手。
        const knownWeight = validWeight(record.dumbbell_weight_kg);
        weightInput.value = knownWeight ? record.dumbbell_weight_kg : "";
        updateOverview();
        showMessage(knownWeight ? "已成功套用訓練菜單" : "已套用菜單，請補填單手啞鈴重量。");
    }


    $("apply-previous").addEventListener(

        "click",

        () => applyRecord(previousRecord)
    );


    $("apply-best").addEventListener(

        "click",

        () => applyRecord(bestRecord)
    );


    // ==============================
    // 10. 加減按鈕
    // ==============================

    document.querySelectorAll(
        "button[data-change]"
    ).forEach(button => {

        button.addEventListener("click", () => {

            const input = $(button.dataset.target);

            const change = Number(
                button.dataset.change
            );

            const min = Number(input.min);

            const max = Number(input.max);

            const current = Number.isFinite(
                input.valueAsNumber
            )
                ? input.valueAsNumber
                : min;

            input.value = Math.min(

                max,

                Math.max(
                    min,
                    input === weightInput
                        ? Math.round((current + change) * 10) / 10
                        : Math.round(current) + change
                )
            );

            updateOverview();
        });
    });


    // ==============================
    // 11. 手動輸入時更新數值
    // ==============================

    [
        setsInput,
        repsInput,
        restInput,
        weightInput
    ].forEach(input => {

        input.addEventListener(

            "input",

            updateOverview
        );
    });



    // ==============================
    // 12. 進入訓練
    // ==============================

    $("settings-form").addEventListener(

        "submit",

        event => {

            event.preventDefault();

            const settings = getSettings();

            if (!validMenu(settings)) {

                showMessage(
                    "請確認訓練設定的數值範圍：組數 1～10、每組 1～50 下、休息 0～300 秒"
                );

                return;
            }

            if (!validWeight(settings.dumbbell_weight_kg)) {

                showMessage(
                    "請填寫單手啞鈴重量（0～100 kg，徒手請填 0）"
                );
                weightInput.focus();

                return;
            }

            // 將訓練設定轉換為網址參數

            const params = new URLSearchParams({

                target_sets: String(
                    settings.target_sets
                ),

                target_reps: String(
                    settings.target_reps
                ),

                rest_seconds: String(
                    settings.rest_seconds
                ),
                dumbbell_weight_kg: String(settings.dumbbell_weight_kg)

            });


            // 顯示本次訓練設定

            console.log(
                "本次訓練設定：",
                settings
            );


            // 展示模式：連接原本的 Flask 攝影機頁面
            // 正式模式：使用組員提供的訓練頁面路徑

            const trainingURL = API.DEMO_MODE

                ? "http://127.0.0.1:8000/"

                : "/training";


            // 跳轉至即時訓練頁面

            window.location.href =
                `${trainingURL}?${params.toString()}`;

        }
    );

    // ==============================
    // 13. 初始化
    // ==============================

    updateOverview();

    loadRecords();

})();
