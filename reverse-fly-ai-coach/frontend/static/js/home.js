
(() => {

    const API = window.ReverseFlyAPI;

    const $ = id =>
        document.getElementById(id);


    // ==============================
    // 1. 顯示使用者資料
    // ==============================

    function displayHome(user, stats) {

        $("username").textContent =
            user.username || "使用者";

        $("current-streak").textContent =
            stats.current_streak ?? "--";

        $("total-sessions").textContent =
            stats.total_sessions ?? "--";

        $("total-reps").textContent =
            stats.total_reps ?? "--";
    }


    // ==============================
    // 2. 顯示訊息
    // ==============================

    function showMessage(text) {

        $("home-message").textContent = text;

        $("home-message").hidden = false;
    }


    // ==============================
    // 3. 載入個人首頁
    // ==============================

    async function loadHome() {

        // 前端展示資料

        if (API.DEMO_MODE) {

            $("demo-notice").hidden = false;

            displayHome(

                {
                    username: "使用者"
                },

                {
                    current_streak: 3,

                    total_sessions: 12,

                    total_reps: 360
                }

            );

            return;
        }


        // 正式後端資料

        try {

            const userResult = await API.request(
                API.ENDPOINTS.me
            );

            const statsResult = await API.request(
                API.ENDPOINTS.home
            );

            displayHome(

                userResult.user,

                statsResult.stats

            );

        } catch (error) {

            if (error.status === 401) {

                window.location.href =
                    API.pageURL("login");

                return;
            }

            showMessage(
                "無法載入個人資料：" + error.message
            );
        }
    }


    // ==============================
    // 4. 登出
    // ==============================

    $("logout-button").addEventListener(

        "click",

        async () => {

            const button = $("logout-button");

            button.disabled = true;

            try {

                if (!API.DEMO_MODE) {

                    await API.request(

                        API.ENDPOINTS.logout,

                        "POST"

                    );
                }

                window.location.href =
                    API.pageURL("login");

            } catch (error) {

                showMessage(error.message);

            } finally {

                button.disabled = false;
            }
        }
    );


    // ==============================
    // 6. 初始化
    // ==============================

    loadHome();

})();
