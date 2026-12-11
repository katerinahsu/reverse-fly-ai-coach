
(() => {

    const API = window.ReverseFlyAPI;

    const $ = id =>
        document.getElementById(id);

    const loginForm = $("login-form");

    const registerForm = $("register-form");

    const message = $("form-message");

    const demoNotice = $("demo-notice");


    // ==============================
    // 1. 顯示展示模式
    // ==============================

    if (API.DEMO_MODE && demoNotice) {

        demoNotice.hidden = false;
    }


    // ==============================
    // 2. 顯示表單訊息
    // ==============================

    function showMessage(text, success = false) {

        message.textContent = text;

        message.hidden = false;

        message.classList.toggle(
            "success",
            success
        );
    }


    // ==============================
    // 3. 密碼顯示及隱藏
    // ==============================

    document.querySelectorAll(
        ".toggle-password"
    ).forEach(button => {

        button.addEventListener("click", () => {

            const input = $(
                button.dataset.target
            );

            const hidden =
                input.type === "password";

            input.type = hidden
                ? "text"
                : "password";

            button.textContent = hidden
                ? "隱藏"
                : "顯示";

            button.setAttribute(
                "aria-pressed",
                String(hidden)
            );
        });
    });


    // ==============================
    // 4. 登入功能
    // ==============================

    if (loginForm) {

        loginForm.addEventListener(
            "submit",
            async event => {

                event.preventDefault();

                message.hidden = true;

                const email =
                    $("email").value.trim();

                const password =
                    $("password").value;

                const submitButton =
                    loginForm.querySelector(
                        '[type="submit"]'
                    );

                submitButton.disabled = true;

                submitButton.textContent =
                    "登入中...";

                try {

                    // 前端展示，不進行真實驗證

                    if (API.DEMO_MODE) {

                        loginForm.reset();

                        window.location.href =
                            API.pageURL("home");

                        return;
                    }


                    // 正式後端登入 API

                    await API.request(

                        API.ENDPOINTS.login,

                        "POST",

                        {
                            email,
                            password
                        }

                    );


                    loginForm.reset();

                    window.location.href =
                        API.pageURL("home");

                } catch (error) {

                    showMessage(error.message);

                } finally {

                    submitButton.disabled = false;

                    submitButton.textContent =
                        "登入";
                }
            }
        );
    }


    // ==============================
    // 5. 註冊功能
    // ==============================

    if (registerForm) {

        registerForm.addEventListener(
            "submit",
            async event => {

                event.preventDefault();

                message.hidden = true;

                const username =
                    $("username").value.trim();

                const email =
                    $("email").value.trim();

                const password =
                    $("password").value;

                const confirmPassword =
                    $("confirm-password").value;


                // 驗證使用者名稱

                if (!username) {

                    showMessage(
                        "請輸入使用者名稱"
                    );

                    return;
                }


                // 驗證密碼長度

                if (password.length < 8) {

                    showMessage(
                        "密碼至少需要 8 個字元"
                    );

                    return;
                }


                // 確認密碼是否一致

                if (password !== confirmPassword) {

                    showMessage(
                        "兩次輸入的密碼不一致"
                    );

                    return;
                }


                const submitButton =
                    registerForm.querySelector(
                        '[type="submit"]'
                    );

                submitButton.disabled = true;

                submitButton.textContent =
                    "建立帳號中...";

                try {

                    // 前端展示，不建立真實帳號

                    if (API.DEMO_MODE) {

                        registerForm.reset();

                        showMessage(

                            "註冊表單測試成功，請返回登入。"
                            + "目前尚未建立真實帳號。",

                            true

                        );

                        return;
                    }


                    // 正式後端註冊 API

                    await API.request(

                        API.ENDPOINTS.register,

                        "POST",

                        {
                            username,
                            email,
                            password
                        }

                    );

                    registerForm.reset();

                    window.location.href =
                        API.pageURL("login");

                } catch (error) {

                    showMessage(error.message);

                } finally {

                    submitButton.disabled = false;

                    submitButton.textContent =
                        "建立帳號";
                }
            }
        );
    }

})();
