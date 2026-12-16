
(() => {

    const API = window.ReverseFlyAPI;
    const $ = id => document.getElementById(id);

    const today = new Date();

    let calendarMonth = new Date(
        today.getFullYear(),
        today.getMonth(),
        1
    );

    let selectedDate = dateKey(today);

    let currentMetric = "error";
    let currentRange = "5";

    let records = [];
    let stats = {};
    let chartOnly = null;


    // ==============================
    // 1. 日期與數值格式
    // ==============================

    function dateKey(date) {

        const year = date.getFullYear();

        const month = String(
            date.getMonth() + 1
        ).padStart(2, "0");

        const day = String(
            date.getDate()
        ).padStart(2, "0");

        return `${year}-${month}-${day}`;
    }


    function daysAgo(days) {

        const date = new Date(today);

        date.setDate(date.getDate() - days);

        return dateKey(date);
    }


    function formatTime(seconds) {

        if (
            !Number.isFinite(seconds)
            || seconds < 0
        ) {
            return "--";
        }

        seconds = Math.floor(seconds);

        const minutes = Math.floor(seconds / 60);
        const remainder = seconds % 60;

        return String(minutes).padStart(2, "0")
            + ":"
            + String(remainder).padStart(2, "0");
    }


    // 從 started_at 取出 HH:MM，用來分辨同一天的多筆紀錄
    function timeOf(record) {
        const match = /T(\d{2}:\d{2})/.exec(String(record?.started_at ?? ""));
        return match ? match[1] : "";
    }

    function withUnit(value, unit) {

        return Number.isFinite(value)
            ? `${value} ${unit}`
            : "--";
    }


    function errorText(value) {

        return Number.isFinite(value)
            ? `${value.toFixed(1)}%`
            : "--";
    }


    // 缺失資料不可當成 0；徒手訓練的明確 0 kg 則為有效重量。
    const validCount = v => Number.isSafeInteger(v) && v >= 0;
    const validWeight = v => Number.isFinite(v) && v >= 0 && v <= 100;
    const kgText = v => Number.isFinite(v) && v >= 0
        ? `${Math.round(v * 10) / 10} kg` : "--";

    function weightOf(record) {
        return validWeight(record.dumbbell_weight_kg) ? record.dumbbell_weight_kg : null;
    }

    function volumeOf(record) {
        const weight = weightOf(record);
        return weight !== null && validCount(record.total_reps) ? weight * 2 * record.total_reps : null;
    }

    function qualityOf(record) {
        const {correct_reps: c, incorrect_reps: i, unreadable_reps: u, total_reps: t} = record;
        return [c, i, u, t].every(validCount) && c + i + u === t && c + i > 0
            ? {correct: c, judged: c + i} : null;
    }

    function accuracyOf(record) {
        const quality = qualityOf(record);
        return quality ? quality.correct / quality.judged * 100 : null;
    }

    function displayProgressStats() {
        const active = records.filter(r => validCount(r.total_reps) && r.total_reps > 0);
        const weighted = active.filter(r => weightOf(r) !== null);
        const judged = active.map(qualityOf).filter(Boolean);
        const maxOf = (rows, getter) => rows.length ? rows.reduce((max, r) => Math.max(max, getter(r)), 0) : null;
        const sum = (rows, getter) => rows.reduce((total, r) => total + getter(r), 0);
        $("completed-sessions").textContent = withUnit(active.length, "次");
        $("total-volume").textContent = weighted.length ? kgText(sum(weighted, volumeOf)) : "--";
        $("overall-accuracy").textContent = judged.length ? errorText(sum(judged, q => q.correct) / sum(judged, q => q.judged) * 100) : "--";
        $("best-weight").textContent = kgText(maxOf(weighted, weightOf));
        $("best-volume").textContent = kgText(maxOf(weighted, volumeOf));
        $("best-reps").textContent = withUnit(maxOf(active, r => r.total_reps), "下");
        $("best-accuracy").textContent = errorText(maxOf(judged, q => q.correct / q.judged * 100));
        $("progress-data-note").textContent = active.length
            ? `重量資料 ${weighted.length}/${active.length} 次；可判讀品質資料 ${judged.length}/${active.length} 次。僅統計已取得的紀錄；正確率按可判讀動作次數加權，最佳重量不代表姿勢達標。`
            : "目前沒有已完成動作的歷史紀錄。";
    }

    function showMessage(text) {

        $("history-message").textContent = text;

        $("history-message").hidden = false;
    }


    // ==============================
    // 2. 前端展示用歷史資料
    // ==============================

    function createDemoRecords() {

        const samples = [

            [19, 24, 8, 230],
            [18, 26, 8, 235],
            [15, 28, 8, 242],
            [11, 28, 7, 250],
            [7, 28, 8, 253],
            [2, 30, 7, 265],
            [1, 32, 7, 270],
            [0, 32, 6, 272]

        ];

        return samples.map(
            ([days, reps, errors, seconds], index) => ({

                id: index + 1,

                training_date: daysAgo(days),

                target_sets: 3,

                target_reps: 12,

                rest_seconds: 60,

                completed_sets: Math.floor(reps / 12),

                total_reps: reps,

                correct_reps: reps - errors,

                incorrect_reps: errors,

                unreadable_reps: 0,

                training_seconds: seconds,

                error_rate:
                    errors / reps * 100

            })
        );
    }


    // ==============================
    // 3. 取得有訓練紀錄的日期
    // ==============================

    function trainedDates() {

        return new Set(

            records

                .filter(record =>
                    record.total_reps > 0
                )

                .map(record =>
                    record.training_date
                )
        );
    }


    // ==============================
    // 4. 展示用統計數據
    // 正式版本由後端提供
    // ==============================

    function createDemoStats() {

        const dates = trainedDates();

        let streak = 0;

        let date = new Date(today);

        while (dates.has(dateKey(date))) {

            streak++;

            date.setDate(date.getDate() - 1);
        }

        let longest = 0;

        for (const key of dates) {

            let count = 0;

            const cursor = new Date(
                key + "T12:00:00"
            );

            while (dates.has(dateKey(cursor))) {

                count++;

                cursor.setDate(
                    cursor.getDate() + 1
                );
            }

            longest = Math.max(longest, count);
        }

        return {

            current_streak: streak,

            longest_streak: longest,

            total_training_days: dates.size,

            total_reps: records.reduce(
                (sum, record) =>
                    sum + record.total_reps,
                0
            )
        };
    }


    // ==============================
    // 5. 顯示累積訓練統計
    // ==============================

    function displayStats() {

        $("current-streak").textContent =
            stats.current_streak ?? "--";

        $("longest-streak").textContent =
            stats.longest_streak ?? "--";

        $("total-days").textContent = withUnit(
            stats.total_training_days,
            "天"
        );

        $("total-reps").textContent = withUnit(
            stats.total_reps,
            "下"
        );

        const latest = records[records.length - 1];

        $("recent-error").textContent = latest
            ? errorText(latest.error_rate)
            : "--";
    }


    // ==============================
    // 6. 顯示本週訓練紀錄
    // ==============================

    function renderWeek() {

        const container = $("weekly-record");

        container.replaceChildren();

        const labels = [
            "一", "二", "三", "四",
            "五", "六", "日"
        ];

        const monday = new Date(today);

        const offset =
            (today.getDay() + 6) % 7;

        monday.setDate(today.getDate() - offset);

        const dates = trainedDates();

        let weeklyCount = 0;

        labels.forEach((label, index) => {

            const date = new Date(monday);

            date.setDate(
                monday.getDate() + index
            );

            const trained = dates.has(
                dateKey(date)
            );

            if (trained) {
                weeklyCount++;
            }

            const day = document.createElement("div");

            day.className = "week-day";

            const name = document.createElement("p");

            name.textContent = label;

            const circle =
                document.createElement("div");

            circle.className =
                trained
                    ? "week-circle active"
                    : "week-circle";

            circle.textContent =
                trained ? "✓" : "●";

            circle.setAttribute(
                "aria-label",
                trained ? "已訓練" : "未訓練"
            );

            day.append(name, circle);

            container.appendChild(day);
        });

        $("weekly-message").textContent =
            `本週已訓練 ${weeklyCount} 天，`
            + "請依自己的身體狀況安排休息。";
    }


    // ==============================
    // 7. 繪製訓練打卡月曆
    // ==============================

    function renderCalendar() {

        const year = calendarMonth.getFullYear();

        const month = calendarMonth.getMonth();

        $("calendar-month").textContent =
            `${year} 年 ${month + 1} 月`;

        const container = $("calendar-days");

        container.replaceChildren();

        const firstDay =
            new Date(year, month, 1).getDay();

        const blanks = (firstDay + 6) % 7;

        const lastDay =
            new Date(year, month + 1, 0).getDate();

        const dates = trainedDates();

        const todayKey = dateKey(today);


        // 填補月曆第一週的空白

        for (let i = 0; i < blanks; i++) {

            container.appendChild(
                document.createElement("div")
            );
        }


        // 建立每一天的日期按鈕

        for (let day = 1; day <= lastDay; day++) {

            const key = dateKey(
                new Date(year, month, day)
            );

            const button =
                document.createElement("button");

            button.type = "button";

            button.className = "calendar-day";

            button.textContent = day;

            button.classList.toggle(
                "trained",
                dates.has(key)
            );

            button.classList.toggle(
                "today",
                key === todayKey
            );

            button.classList.toggle(
                "selected",
                key === selectedDate
            );

            button.disabled = key > todayKey;

            button.setAttribute(
                "aria-label",
                key + (
                    dates.has(key)
                        ? " 已訓練"
                        : " 無訓練紀錄"
                )
            );

            button.setAttribute(
                "aria-pressed",
                String(key === selectedDate)
            );

            button.addEventListener("click", () => {

                selectedDate = key;

                renderCalendar();

                renderSelectedDate();
            });

            container.appendChild(button);
        }


        // 不允許切換到未來月份

        $("next-month").disabled =

            year === today.getFullYear()

            && month === today.getMonth();
    }


    function changeMonth(amount) {

        calendarMonth = new Date(

            calendarMonth.getFullYear(),

            calendarMonth.getMonth() + amount,

            1
        );

        selectedDate = dateKey(calendarMonth);

        renderCalendar();

        renderSelectedDate();
    }


    $("previous-month").addEventListener(
        "click",
        () => changeMonth(-1)
    );

    $("next-month").addEventListener(
        "click",
        () => changeMonth(1)
    );


    // ==============================
    // 8. 建立歷史訓練卡片
    // ==============================

    function createRecordCard(record) {

        const card = document.createElement("article");

        card.className = "history-record";

        const date = document.createElement("strong");

        date.textContent =
            record.training_date.replaceAll("-", "/")
            + (timeOf(record) ? " " + timeOf(record) : "");

        card.appendChild(date);

        const grid = document.createElement("div");

        grid.className = "record-stats";

        const items = [

            [
                "總次數",
                withUnit(record.total_reps, "下")
            ],

            [
                "錯誤率",
                errorText(record.error_rate)
            ],

            [
                "訓練時間",
                formatTime(record.training_seconds)
            ]
        ];

        items.forEach(([label, value], index) => {

            const item =
                document.createElement("div");

            const name =
                document.createElement("p");

            name.textContent = label;

            const number =
                document.createElement("strong");

            number.textContent = value;

            if (index === 1) {
                number.className = "error-value";
            }

            item.append(name, number);

            grid.appendChild(item);
        });

        card.appendChild(grid);


        // 可展開的訓練詳情

        const details =
            document.createElement("details");

        details.className = "record-details";

        const summary =
            document.createElement("summary");

        summary.textContent = "展開本次數據";

        const arrow =
            document.createElement("span");

        arrow.className = "record-arrow";

        arrow.textContent = "›";

        summary.appendChild(arrow);

        details.appendChild(summary);


        const detailItems = [
            ["單手啞鈴重量", kgText(weightOf(record))],
            ["訓練總負重", kgText(volumeOf(record))],
            ["動作正確率", errorText(accuracyOf(record))],

            [
                "設定組數",
                withUnit(record.target_sets, "組")
            ],

            [
                "每組目標",
                withUnit(record.target_reps, "下")
            ],

            [
                "組間休息",
                withUnit(record.rest_seconds, "秒")
            ],

            [
                "完成組數",
                withUnit(record.completed_sets, "組")
            ],

            [
                "正確動作",
                withUnit(record.correct_reps, "下")
            ],

            [
                "錯誤動作",
                withUnit(record.incorrect_reps, "下")
            ],

            [
                "無法判讀",
                withUnit(record.unreadable_reps, "下")
            ]
        ];


        detailItems.forEach(([label, value]) => {

            const row =
                document.createElement("div");

            row.className = "record-detail-row";

            const name =
                document.createElement("span");

            const number =
                document.createElement("strong");

            name.textContent = label;

            number.textContent = value;

            row.append(name, number);

            details.appendChild(row);
        });


        card.appendChild(details);
        if (record.source) {
            const report = document.createElement('a');
            report.href = '/summary?id=' + record.session_id;
            report.textContent = '開啟完整報告（' + (record.source === 'live' ? '即時訓練' : '錄影分析') + '・逐下判定）→';
            report.style.cssText = 'display:block;padding:12px 0 0;color:var(--green);font-weight:bold';
            card.appendChild(report);
            if(record.has_motion){
                const replay=document.createElement('a');
                replay.href='/motion?id='+record.session_id;
                replay.textContent=record.source==='video'?'真人疊圖與 3D 回放 ›':'3D 回放 ›';
                replay.style.cssText='display:inline-block;background:var(--green);color:white;padding:10px 16px;border-radius:12px;margin:6px 0 14px';
                card.appendChild(replay);
            }
        }

        return card;
    }


    // ==============================
    // 9. 顯示點選日期的訓練紀錄
    // ==============================

    function renderSelectedDate() {

        const container = $("selected-date-record");

        container.replaceChildren();

        const matches = records.filter(

            record =>
                record.training_date === selectedDate
        );

        const heading = document.createElement("div");

        heading.className = "date-heading";

        const date = document.createElement("strong");

        date.textContent =
            selectedDate.replaceAll("-", "/");

        const status = document.createElement("span");

        status.textContent = matches.length

            ? `${matches.length} 筆訓練紀錄`

            : "無訓練紀錄";

        heading.append(date, status);

        container.appendChild(heading);

        // 與下方歷史清單一致：由新到舊
        matches.slice().reverse().forEach(record => {

            container.appendChild(
                createRecordCard(record)
            );
        });
    }


    // ==============================
    // 10. 歷史訓練清單
    // ==============================

    function renderHistoryList() {

        const container = $("history-list");

        container.replaceChildren();

        if (records.length === 0) {

            const empty = document.createElement("p");

            empty.className = "empty-record";

            empty.textContent = "尚無歷史訓練紀錄";

            container.appendChild(empty);

            return;
        }

        records.slice().reverse().forEach(record => {

            container.appendChild(
                createRecordCard(record)
            );
        });
    }


    // ==============================
    // 11. 建立 SVG 圖形
    // ==============================

    function svgElement(tag, attributes, content) {

        const element = document.createElementNS(

            "http://www.w3.org/2000/svg",

            tag
        );

        Object.entries(attributes).forEach(
            ([name, value]) => {

                element.setAttribute(name, value);
            }
        );

        if (content !== undefined) {
            element.textContent = content;
        }

        return element;
    }


    function getMetric(record) {
        if (chartOnly !== null) {
            return currentMetric === "error" ? record.error_rate
                : currentMetric === "accuracy" ? record.accuracy : null;
        }
        if (currentMetric === "weight") return weightOf(record);
        if (currentMetric === "volume") return volumeOf(record);
        if (currentMetric === "accuracy") return accuracyOf(record);

        if (currentMetric === "error") {
            return record.error_rate;
        }

        if (currentMetric === "reps") {
            return record.total_reps;
        }

        return record.training_seconds;
    }


    function metricText(value) {
        if (currentMetric === "weight" || currentMetric === "volume") return kgText(value);
        if (currentMetric === "accuracy") return errorText(value);

        if (currentMetric === "error") {
            return errorText(value);
        }

        if (currentMetric === "time") {
            return formatTime(value);
        }

        return String(value);
    }


    // ==============================
    // 12. 繪製訓練趨勢圖
    // ==============================

    function renderChart() {

        const chart = $("trend-chart");

        chart.replaceChildren();

        const source = chartOnly ?? records;
        const filtered = currentRange === "all"
            ? source : source.slice(-Number(currentRange));

        // 同一天有多筆時，橫軸加上時間
        const dateCounts = {};
        filtered.forEach(record => {
            dateCounts[record.training_date] = (dateCounts[record.training_date] ?? 0) + 1;
        });
        const sameDay = record => dateCounts[record.training_date] > 1;

        const width = Math.max(
            560,
            filtered.length * 85 + 90
        );

        const height = 300;

        chart.setAttribute(
            "viewBox",
            `0 0 ${width} ${height}`
        );

        // 紀錄太多時允許左右滑動

        chart.style.minWidth =
            Math.max(
                300,
                filtered.length * 55 + 70
            ) + "px";


        const values = filtered

            .map(getMetric)

            .filter(value =>
                Number.isFinite(value)
                && value >= 0
            );


        if (values.length === 0) {

            chart.appendChild(

                svgElement("text", {

                    x: width / 2,

                    y: 150,

                    "text-anchor": "middle",

                    fill: "#53636F",

                    "font-size": 18

                }, "尚無可顯示的訓練數據")
            );

            $("chart-note").textContent = chartOnly !== null
                ? "後端尚無可判讀的此項數值；缺失值不視為 0。" : "";

            return;
        }


        const maximum = Math.max(...values);

        let top;

        if (currentMetric === "accuracy") {
            top = 100;
        } else if (currentMetric === "weight" || currentMetric === "volume") {
            top = Math.max(currentMetric === "weight" ? 2 : 4, Math.ceil(maximum / (currentMetric === "weight" ? 2 : 4)) * (currentMetric === "weight" ? 2 : 4));
        } else if (currentMetric === "error") {

            top = maximum <= 40 ? 40 : 100;

        } else if (currentMetric === "time") {

            top = Math.max(
                60,
                Math.ceil(maximum / 60) * 60
            );

        } else {

            top = Math.max(
                4,
                Math.ceil(maximum / 4) * 4
            );
        }


        const left = 65;
        const right = width - 30;
        const bottom = 240;
        const plotHeight = 200;

        const chartWidth = right - left;

        const spacing =
            chartWidth / filtered.length;

        const x = index =>
            left + spacing * (index + 0.5);

        const y = value =>
            bottom - (value / top) * plotHeight;


        // 水平座標線

        for (let i = 0; i <= 4; i++) {

            const value = top * i / 4;

            const lineY = y(value);

            chart.appendChild(

                svgElement("line", {

                    x1: left,
                    x2: right,

                    y1: lineY,
                    y2: lineY,

                    stroke: "#CBD8DF",

                    "stroke-dasharray": "5 5"
                })
            );

            chart.appendChild(

                svgElement("text", {

                    x: left - 10,
                    y: lineY + 5,

                    "text-anchor": "end",

                    "font-size": 14,

                    fill: "#53636F"

                }, metricText(value))
            );
        }


        // 折線圖
        // 缺少資料時中斷折線，不假設數值為零

        if (currentMetric !== "reps") {

            let path = "";

            let previousValid = false;

            filtered.forEach((record, index) => {

                const value = getMetric(record);

                if (
                    !Number.isFinite(value)
                    || value < 0
                ) {

                    previousValid = false;

                    return;
                }

                path +=

                    `${previousValid ? "L" : "M"} `

                    + `${x(index)} ${y(value)} `;

                previousValid = true;
            });

            chart.appendChild(

                svgElement("path", {

                    d: path,

                    stroke: "#304F6D",

                    "stroke-width": 4,

                    "stroke-linejoin": "round",

                    fill: "none"
                })
            );
        }


        // 長條、資料點與數字

        filtered.forEach((record, index) => {

            const value = getMetric(record);

            const pointX = x(index);

            if (
                Number.isFinite(value)
                && value >= 0
            ) {

                const pointY = y(value);

                if (currentMetric === "reps") {

                    const barWidth = Math.min(
                        spacing * 0.6,
                        38
                    );

                    chart.appendChild(

                        svgElement("rect", {

                            x: pointX - barWidth / 2,

                            y: pointY,

                            width: barWidth,

                            height: bottom - pointY,

                            rx: 5,

                            fill: "#304F6D"
                        })
                    );

                } else {

                    chart.appendChild(

                        svgElement("circle", {

                            cx: pointX,

                            cy: pointY,

                            r: 6,

                            fill: "#304F6D"
                        })
                    );
                }

                chart.appendChild(

                    svgElement("text", {

                        x: pointX,

                        y: pointY - 12,

                        "text-anchor": "middle",

                        "font-size": 14,

                        "font-weight": "bold",

                        fill: "#24384A"

                    }, metricText(value))
                );
            }

            chart.appendChild(

                svgElement("text", {

                    x: pointX,

                    y: 270,

                    "text-anchor": "middle",

                    "font-size": 13,

                    fill: "#53636F"

                }, record.training_date
                    .slice(5)
                    .replace("-", "/")
                    + (sameDay(record) && timeOf(record) ? " " + timeOf(record) : ""))
            );
        });


        const missing =
            filtered.length - values.length;

        $("chart-note").textContent =
            missing > 0

                ? `有 ${missing} 筆尚未分析的資料，圖表不以 0 代替。`

                : `目前顯示 ${filtered.length} 筆${chartOnly !== null ? "後端趨勢資料" : "訓練紀錄"}。`;
    }


    // ==============================
    // 13. 圖表類型及篩選按鈕
    // ==============================

    function bindFilter(attribute, callback) {

        const buttons = document.querySelectorAll(
            `button[data-${attribute}]`
        );

        buttons.forEach(button => {

            button.addEventListener("click", () => {

                buttons.forEach(item => {

                    const active = item === button;

                    item.classList.toggle(
                        "active",
                        active
                    );

                    item.setAttribute(
                        "aria-pressed",
                        String(active)
                    );
                });

                callback(button.dataset[attribute]);

                renderChart();
            });
        });
    }


    bindFilter("metric", value => {
        currentMetric = value;
    });


    bindFilter("range", value => {
        currentRange = value;
    });


    // ==============================
    // 14. 從後端取得歷史資料
    // ==============================

    function showUnavailableDetails() {
        $("progress-data-note").textContent = "完整歷史資料尚未載入，暫不計算個人紀錄。";
        $("calendar-month").textContent = `${calendarMonth.getFullYear()} 年 ${calendarMonth.getMonth() + 1} 月`;
        $("weekly-message").textContent = "尚無完整打卡資料。";
        $("selected-date-record").textContent = "待後端提供完整訓練日期及明細。";
        $("history-list").textContent = "完整歷史清單尚未串接。";
        for (const button of document.querySelectorAll(".calendar-navigation button")) button.disabled = true;
    }

    async function loadChartOnly() {
        const result = await API.request("/my/chart-data");
        const {labels, datasets} = result.chart_data ?? {};
        const errors = datasets?.error_rate;
        const accuracy = datasets?.accuracy;
        if (!Array.isArray(labels) || !Array.isArray(errors) || !Array.isArray(accuracy)
            || labels.length !== errors.length || labels.length !== accuracy.length
            || !labels.every(date => typeof date === "string" && /^\d{4}-\d{2}-\d{2}$/.test(date))) {
            throw new Error("趨勢資料格式不正確");
        }
        const rate = v => Number.isFinite(v) && v >= 0 && v <= 100 ? v : null;
        chartOnly = labels.map((training_date, index) => ({
            training_date, error_rate: rate(errors[index]), accuracy: rate(accuracy[index])
        })).sort((a, b) => a.training_date.localeCompare(b.training_date));
        showUnavailableDetails();
        showMessage("已載入後端初步趨勢（錯誤率、正確率）；總次數、打卡、重量及完整明細待同步。判讀標準尚待驗證。");
        for (const button of document.querySelectorAll("button[data-metric]")) {
            button.disabled = !["error", "accuracy"].includes(button.dataset.metric);
        }
        for (const button of document.querySelectorAll("button[data-range]")) {
            button.textContent = button.textContent.replace("次", "筆");
        }
        currentMetric = "error";
        renderChart();
    }

    async function loadHistory() {

        if (API.DEMO_MODE) {

            $("demo-notice").hidden = false;

            records = createDemoRecords();

            stats = createDemoStats();

        } else {

            try {

                // 預留給組員的正式 API

                const result = await API.request(
                    "/api/history"
                );

                if (!Array.isArray(result.records)) {

                    throw new Error(
                        "歷史紀錄資料格式不正確"
                    );
                }

                records = result.records.filter(

                    record =>
                        record
                        && typeof record.training_date
                            === "string"
                        && /^\d{4}-\d{2}-\d{2}$/.test(
                            record.training_date
                        )
                );

                stats = result.stats ?? {};

            } catch (error) {

                if (error.status === 401) {

                    window.location.href =
                        API.pageURL("login");

                    return;
                }

                if ([404, 405].includes(error.status)) {
                    try {
                        await loadChartOnly();
                        return;
                    } catch (chartError) {
                        if (chartError.status === 401) {
                            window.location.href = API.pageURL("login");
                            return;
                        }
                        error = chartError;
                    }
                }
                showUnavailableDetails();
                for (const button of document.querySelectorAll(".filter-group button")) button.disabled = true;
                renderChart();
                showMessage(
                    "無法載入歷史紀錄："
                    + error.message
                );

                return;
            }
        }


        // 日期由舊到新排列

        records.sort((a, b) =>

            a.training_date.localeCompare(
                b.training_date
            )

            || String(a.started_at ?? "")
                .localeCompare(
                    String(b.started_at ?? "")
                )
        );


        displayStats();
        displayProgressStats();

        renderWeek();

        renderCalendar();

        renderSelectedDate();

        renderChart();

        renderHistoryList();
    }


    // ==============================
    // 15. 初始化
    // ==============================

    loadHistory();

})();
