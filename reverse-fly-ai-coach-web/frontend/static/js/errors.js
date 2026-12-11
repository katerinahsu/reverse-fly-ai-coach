
(() => {

    const API = window.ReverseFlyAPI;

    const $ = id => document.getElementById(id);

    let records = [];
    let categories = [];
    let stats = {};
    let currentRange = "5";


    // ==============================
    // 1. 錯誤動作類型與改善建議
    // ==============================

    const ERROR_TYPES = {

        low_raise: {

            name: "手臂抬舉幅度不足",

            description:
                "手臂抬舉幅度未達本次訓練的判定門檻。",

            advice:
                "在舒適且可控制的範圍內，"
                + "緩慢向兩側抬起手臂。"
        },

        unstable_torso: {

            name: "軀幹不穩定",

            description:
                "抬舉及下放過程中，軀幹角度變動較大。",

            advice:
                "維持身體前傾，"
                + "避免利用身體晃動帶動手臂。"
        },

        elbow_angle: {

            name: "手肘角度不適當",

            description:
                "動作過程中的手肘角度超出設定範圍。",

            advice:
                "讓手肘保持自然微彎，"
                + "避免完全伸直或鎖死。"
        },

        too_fast: {

            name: "動作速度過快",

            description:
                "單次動作時間低於設定門檻。",

            advice:
                "放慢手臂抬舉與下放的速度，"
                + "維持動作控制。"
        }
    };


    // ==============================
    // 2. 共用工具
    // ==============================

    function createElement(tag, className, text) {

        const element = document.createElement(tag);

        if (className) {
            element.className = className;
        }

        if (text !== undefined) {
            element.textContent = text;
        }

        return element;
    }


    function withUnit(value, unit) {

        return Number.isFinite(value)
            ? `${value} ${unit}`
            : "--";
    }


    function errorText(value) {

        return Number.isFinite(value)
            && value >= 0
            && value <= 100

            ? `${value.toFixed(1)}%`

            : "--";
    }


    function dateKey(date) {

        return `${date.getFullYear()}-`

            + String(date.getMonth() + 1)
                .padStart(2, "0")

            + "-"

            + String(date.getDate())
                .padStart(2, "0");
    }


    function daysAgo(days) {

        const date = new Date();

        date.setDate(date.getDate() - days);

        return dateKey(date);
    }


    function showMessage(text) {

        $("errors-message").textContent = text;

        $("errors-message").hidden = false;
    }


    function getErrorInfo(code) {

        if (Object.hasOwn(ERROR_TYPES, code)) {
            return ERROR_TYPES[code];
        }

        return {

            name: "其他動作問題",

            description:
                "此錯誤類型尚未提供詳細說明。",

            advice:
                "等待動作分析模組提供改善建議。"
        };
    }


    // ==============================
    // 3. 建立展示用紀錄
    // ==============================

    function createDemoRecords() {

        const samples = [

            [19, 24, [3, 2, 2, 1]],

            [18, 26, [3, 2, 2, 1]],

            [15, 28, [3, 2, 2, 1]],

            [11, 28, [3, 2, 1, 1]],

            [7, 28, [3, 2, 2, 1]],

            [2, 30, [3, 2, 1, 1]],

            [1, 32, [3, 2, 1, 1]],

            [0, 32, [3, 2, 1, 0]]
        ];

        const codes = Object.keys(ERROR_TYPES);

        return samples.map(

            ([days, reps, counts], index) => {

                const incorrect = counts.reduce(
                    (sum, count) => sum + count,
                    0
                );

                return {

                    id: index + 1,

                    training_date: daysAgo(days),

                    total_reps: reps,

                    incorrect_reps: incorrect,

                    error_rate:
                        incorrect / reps * 100,

                    errors: codes.map(

                        (code, i) => ({

                            code,

                            count: counts[i]

                        })

                    ).filter(item => item.count > 0)
                };
            }
        );
    }


    // ==============================
    // 4. 展示資料的錯誤類型統計
    // ==============================

    function createDemoCategories() {

        const totals = {};

        records.forEach(record => {

            record.errors.forEach(error => {

                totals[error.code] =

                    (totals[error.code] || 0)

                    + error.count;
            });
        });

        return Object.entries(totals)

            .map(([code, count]) => ({

                code,

                count
            }))

            .sort((a, b) => b.count - a.count);
    }


    function createDemoStats() {

        const latest =
            records[records.length - 1];

        return {

            total_errors: records.reduce(

                (sum, record) =>
                    sum + record.incorrect_reps,

                0
            ),

            recent_error_rate:
                latest?.error_rate ?? null,

            error_types: categories.length
        };
    }


    // ==============================
    // 5. 顯示累積統計
    // ==============================

    function renderStats() {

        $("total-errors").textContent =

            withUnit(stats.total_errors, "下");


        $("recent-error-rate").textContent =

            errorText(stats.recent_error_rate);


        $("error-types").textContent =

            withUnit(stats.error_types, "種");
    }


    // ==============================
    // 6. 繪製錯誤動作長條圖
    // ==============================

    function renderChart() {

        const container = $("error-chart");

        container.replaceChildren();

        if (categories.length === 0) {

            container.appendChild(

                createElement(

                    "p",

                    "empty-message",

                    "目前尚無可顯示的錯誤分析資料。"
                )
            );

            return;
        }


        const maximum = Math.max(

            1,

            ...categories.map(item => item.count)
        );


        categories.forEach(error => {

            const info = getErrorInfo(error.code);

            const item = createElement(
                "div",
                "error-bar-item"
            );

            const header = createElement(
                "div",
                "error-bar-header"
            );

            const label = createElement(
                "span",
                "",
                info.name
            );

            const count = createElement(
                "strong",
                "",
                `${error.count} 次`
            );

            header.append(label, count);


            const track = createElement(
                "div",
                "error-bar-track"
            );

            const fill = createElement(
                "div",
                "error-bar-fill"
            );

            fill.style.width =
                `${error.count / maximum * 100}%`;

            track.appendChild(fill);

            item.append(header, track);

            container.appendChild(item);
        });
    }


    // ==============================
    // 7. 動作改善建議
    // ==============================

    function renderSuggestions() {

        const container = $("suggestion-list");

        container.replaceChildren();

        if (categories.length === 0) {

            container.appendChild(

                createElement(

                    "p",

                    "empty-message",

                    "目前尚無個人化動作改善建議。"
                )
            );

            return;
        }


        categories.forEach(error => {

            const info = getErrorInfo(error.code);

            const card = createElement(
                "article",
                "suggestion-card"
            );


            const header = createElement(
                "div",
                "suggestion-header"
            );

            const title = createElement(
                "h3",
                "",
                info.name
            );

            const count = createElement(
                "span",
                "error-count",
                `${error.count} 次`
            );

            header.append(title, count);


            const description = createElement(
                "p",
                "suggestion-description",
                info.description
            );


            const advice = createElement(
                "div",
                "advice"
            );

            advice.append(

                createElement(
                    "h4",
                    "",
                    "改善建議"
                ),

                createElement(
                    "p",
                    "",
                    info.advice
                )
            );


            card.append(
                header,
                description,
                advice
            );

            container.appendChild(card);
        });
    }


    // ==============================
    // 8. 建立歷史錯誤紀錄卡片
    // ==============================

    function createHistoryCard(record) {

        const card = createElement(
            "article",
            "error-history-card"
        );

        const header = createElement(
            "div",
            "error-history-header"
        );

        header.appendChild(

            createElement(

                "strong",

                "",

                record.training_date
                    .replaceAll("-", "/")
            )
        );


        const values = createElement(
            "div",
            "history-values"
        );

        const items = [

            [
                "總動作次數",
                withUnit(record.total_reps, "下")
            ],

            [
                "錯誤動作",
                withUnit(record.incorrect_reps, "下")
            ],

            [
                "錯誤率",
                errorText(record.error_rate)
            ]
        ];

        items.forEach(([label, value], index) => {

            const item = createElement("div");

            const name = createElement(
                "p",
                "",
                label
            );

            const number = createElement(

                "strong",

                index > 0 ? "error-value" : "",

                value
            );

            item.append(name, number);

            values.appendChild(item);
        });


        // 展開及收合錯誤詳情

        const details = createElement("details");

        const summary = createElement(
            "summary",
            "",
            "查看錯誤詳情"
        );

        summary.appendChild(

            createElement(
                "span",
                "detail-arrow",
                "›"
            )
        );

        details.appendChild(summary);


        if (!Array.isArray(record.errors)) {

            details.appendChild(

                createElement(

                    "p",

                    "empty-message",

                    "本次訓練尚未提供詳細錯誤分析。"
                )
            );

        } else {

            const validErrors = record.errors.filter(

                error => error

                    && Number.isInteger(error.count)

                    && error.count > 0
            );


            if (validErrors.length === 0) {

                details.appendChild(

                    createElement(

                        "p",

                        "empty-message",

                        "本次沒有已記錄的錯誤類型。"
                    )
                );
            }


            validErrors.forEach(error => {

                const info = getErrorInfo(error.code);

                const row = createElement(
                    "div",
                    "detail-row"
                );

                row.append(

                    createElement(
                        "span",
                        "",
                        info.name
                    ),

                    createElement(
                        "strong",
                        "",
                        `${error.count} 次`
                    )
                );

                details.appendChild(row);
            });
        }


        card.append(
            header,
            values,
            details
        );

        return card;
    }


    // ==============================
    // 9. 顯示歷史錯誤紀錄
    // ==============================

    function renderHistory() {

        const container = $("error-history-list");

        container.replaceChildren();

        const filtered = currentRange === "all"

            ? records

            : records.slice(-Number(currentRange));


        if (filtered.length === 0) {

            container.appendChild(

                createElement(

                    "p",

                    "empty-message",

                    "目前尚無歷史錯誤紀錄。"
                )
            );

            return;
        }


        filtered.slice().reverse().forEach(record => {

            container.appendChild(
                createHistoryCard(record)
            );
        });
    }


    // ==============================
    // 10. 歷史紀錄篩選
    // ==============================

    const filterButtons = document.querySelectorAll(
        "button[data-range]"
    );

    filterButtons.forEach(button => {

        button.addEventListener("click", () => {

            currentRange = button.dataset.range;

            filterButtons.forEach(item => {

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

            renderHistory();
        });
    });


    // ==============================
    // 11. 載入錯誤紀錄
    // ==============================

    async function loadErrors() {

        if (API.DEMO_MODE) {

            $("demo-notice").hidden = false;

            records = createDemoRecords();

            categories = createDemoCategories();

            stats = createDemoStats();

        } else {

            try {

                // 正式 API 路徑暫定
                // 等待組員完成後端資料串接

                const result = await API.request(
                    "/api/errors"
                );


                if (
                    !Array.isArray(result.records)
                    || !Array.isArray(result.categories)
                ) {

                    throw new Error(
                        "錯誤紀錄資料格式不正確"
                    );
                }


                records = result.records.filter(

                    record => record

                        && typeof record.training_date
                            === "string"

                        && /^\d{4}-\d{2}-\d{2}$/.test(
                            record.training_date
                        )
                );


                categories = result.categories

                    .filter(error => error

                        && typeof error.code === "string"

                        && Number.isInteger(error.count)

                        && error.count > 0
                    )

                    .sort((a, b) => b.count - a.count);


                stats = result.stats ?? {};

            } catch (error) {

                if (error.status === 401) {

                    window.location.href =
                        API.pageURL("login");

                    return;
                }

                showMessage(

                    "無法載入錯誤紀錄："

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


        renderStats();

        renderChart();

        renderSuggestions();

        renderHistory();
    }


    // ==============================
    // 12. 初始化
    // ==============================

    loadErrors();

})();
