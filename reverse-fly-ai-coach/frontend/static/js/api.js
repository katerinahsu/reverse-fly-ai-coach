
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

        login: "/api/login",

        register: "/api/register",

        logout: "/api/logout",

        me: "/api/me",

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
        data = null
    ) {

        if (DEMO_MODE) {

            throw new Error(
                "展示模式不會傳送真實帳號資料"
            );
        }

        const options = {

            method,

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

        } catch {

            const error = new Error(
                "後端尚未提供有效的 API 回應"
            );

            error.status = response.status;

            throw error;
        }

        if (!response.ok || result.success === false) {

            const error = new Error(

                result.message
                || "操作失敗，請稍後再試"

            );

            error.status = response.status;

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
