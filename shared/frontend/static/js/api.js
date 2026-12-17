
// ==============================
// 統一前後端 API 介面
// ==============================

(() => {

    // 只有本機靜態展示頁面才能使用展示模式
    const DEMO_MODE =

        ["127.0.0.1", "localhost"]
            .includes(window.location.hostname)

        && window.location.pathname
            .startsWith("/templates/")

        && new URLSearchParams(
            window.location.search
        ).get("demo") === "1";


    // ==============================
    // API 路徑
    // 等組員確認後可統一修改
    // ==============================

    const ENDPOINTS = {

        login: "/login",

        register: "/register",

        logout: "/logout",

        me: "/me",

        home: "/api/home"
    };


    // ==============================
    // 頁面跳轉路徑
    // ==============================

    function pageURL(page) {

        if (DEMO_MODE) {

            return `/templates/${page}.html?demo=1`;
        }

        return `/${page}`;
    }


    // ==============================
    // 統一 API 請求
    // ==============================

    async function request(
        url,
        method = "GET",
        data = null,
        { signal, keepalive = false } = {}
    ) {

        if (DEMO_MODE) {

            throw new Error(
                "展示模式不會傳送真實帳號資料"
            );
        }

        const options = {

            method, signal, keepalive,

            credentials: "same-origin",

            headers: {
                "Accept": "application/json"
            }
        };

        // 若後端提供 CSRF Token，則一併傳送

        const csrf = document.querySelector(
            'meta[name="csrf-token"]'
        );

        if (csrf && method !== "GET") {

            options.headers["X-CSRF-Token"] =
                csrf.content;
        }

        if (data !== null) {

            options.headers["Content-Type"] =
                "application/json";

            options.body = JSON.stringify(data);
        }

        const response = await fetch(url, options);

        let result;

        try {

            result = await response.json();

        } catch (cause) {
            if (signal?.aborted) throw cause;

            const error = new Error(
                "後端尚未提供有效的 API 回應"
            );

            error.status = response.status;

            throw error;
        }

        if (!response.ok || result.success === false) {

            let errorMessage = "操作失敗，請稍後再試";

            if (response.status === 401 && url === ENDPOINTS.login) {

                errorMessage = "帳號尚未註冊或帳號密碼錯誤";

            } else if (typeof result.detail === "string") {

                errorMessage = result.detail;

            } else if (typeof result.message === "string") {

                errorMessage = result.message;

            } else if (response.status === 422) {

                errorMessage = "輸入資料不符合規定，請重新確認";
            }

            const error = new Error(errorMessage);

            error.status = response.status;
            error.code = result.code;

            throw error;
        }

        return result;
    }


    // ==============================
    // 提供其他 JavaScript 使用
    // ==============================

    window.ReverseFlyAPI = {

        DEMO_MODE,

        ENDPOINTS,

        request,

        pageURL

    };


    // 統一設定頁面跳轉連結

    document.querySelectorAll(
        "[data-page]"
    ).forEach(link => {

        link.href = pageURL(
            link.dataset.page
        );
    });

})();

// ==============================
// 正式動作分析 API
// ==============================

;(() => {

    const API = window.ReverseFlyAPI;

    API.workout = {

        // 建立本次訓練紀錄
        create() {

            return API.request(
                "/my/workouts",
                "POST",
                {
                    completed_sets: 0,
                    total_reps: 0,
                    duration_seconds: 0,
                    error_count: 0
                }
            );
        },

        // 開始動作分析
        start(sessionId) {

            return API.request(
                `/my/workouts/${sessionId}/start-analysis`,
                "POST"
            );
        },

        // 傳送人體關鍵點
        analyze(sessionId, frame) {

            return API.request(
                `/my/workouts/${sessionId}/analyze-frame`,
                "POST",
                {
                    frame_id: frame.frame_id,
                    landmarks: frame.landmarks
                }
            );
        },

        // 結束動作分析
        stop(sessionId) {

            return API.request(
                `/my/workouts/${sessionId}/stop-analysis`,
                "POST"
            );
        }

    };

})();