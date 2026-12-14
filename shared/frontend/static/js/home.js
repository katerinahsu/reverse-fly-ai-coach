
(() => {

    const API = window.ReverseFlyAPI;

    const $ = id =>
        document.getElementById(id);


    // ==============================
    // 1. 顯示使用者資料
    // ==============================

    function displayHome(user, stats) {

        const savedUsername =
            sessionStorage.getItem("rf_username");

        if ($("username").dataset.profileEdited !== "true") {
            $("username").textContent = user?.display_name || user?.username || savedUsername || "使用者";
            $("header-username").textContent = $("username").textContent;
        }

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

            const savedUsername =
                sessionStorage.getItem("rf_username");

            displayHome(
                {
                    username: savedUsername || "使用者"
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

            let profile = userResult.user ?? userResult;
            try { profile = await API.request("/my/profile"); }
            catch (error) { if (error.status === 401) throw error; }

            const statsResult = await API.request(
                API.ENDPOINTS.home
            );

            displayHome(

                profile,

                statsResult.stats

            );

        } catch (error) {

            if (error.status === 401) {

                sessionStorage.removeItem("rf_username");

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


    // ==============================
    // 4. 登出
    // ==============================

    $("logout-button").addEventListener(

        "click",

        async (event) => {

            event.preventDefault();

            const button = $("logout-button");

            if (button.disabled) return;

            // 詢問使用者是否確定登出

            const confirmed = window.confirm(
                (window.RFLanguage?.t("確定要登出帳號嗎？") ?? "確定要登出帳號嗎？")
            );

            // 如果使用者按下取消

            if (!confirmed) {
                return;
            }

            // 如果使用者按下確定

            button.disabled = true;

            try {

                // 正式模式：通知後端登出

                if (!API.DEMO_MODE) {

                    await API.request(

                        API.ENDPOINTS.logout,

                        "POST"

                    );
                }

                // 返回登入頁面

                window.location.replace(
                    API.pageURL("login")
                );

            } catch (error) {

                showMessage(
                    error.message || "登出失敗，請稍後再試"
                );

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
