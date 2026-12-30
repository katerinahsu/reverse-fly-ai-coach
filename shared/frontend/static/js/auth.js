
(() => {

    const API = window.ReverseFlyAPI;

    const $ = id => document.getElementById(id);

    const loginForm = $("login-form");
    const registerForm = $("register-form");
    const message = $("form-message");
    const demoNotice = $("demo-notice");

    // ==============================
    // 1. 展示模式
    // ==============================

    if (API.DEMO_MODE && demoNotice) {
        demoNotice.hidden = false;
    }

    const renderNotice = $("render-notice");
    if (
        window.location.hostname.endsWith(".onrender.com")
        && renderNotice
    ) {
        renderNotice.hidden = false;
    }

    // ==============================
    // 2. 一般錯誤提示
    // ==============================

    function showMessage(text, success = false) {

        if (!message) return;

        message.textContent = text;
        message.hidden = false;

        message.classList.toggle("success", success);
    }

    function hideMessage() {

        if (message) {
            message.hidden = true;
        }
    }

    // ==============================
    // 3. 上方浮動成功通知
    // ==============================

    function showSuccessToast(title, description) {

        const oldToast = $("success-toast");

        if (oldToast) {
            oldToast.remove();
        }

        const toast = document.createElement("div");

        toast.id = "success-toast";
        toast.className = "success-toast";
        toast.setAttribute("role", "status");

        const icon = document.createElement("div");
        icon.className = "toast-icon";
        icon.textContent = "✓";

        const content = document.createElement("div");

        const heading = document.createElement("h3");
        heading.textContent = title;

        const detail = document.createElement("p");
        detail.textContent = description;

        content.append(heading, detail);
        toast.append(icon, content);

        document.body.appendChild(toast);
    }

    // ==============================
    // 4. 密碼顯示及隱藏
    // ==============================

    document.querySelectorAll(
        ".toggle-password"
    ).forEach(button => {

        button.addEventListener("click", () => {

            const input = $(button.dataset.target);

            if (!input) return;

            const hidden = input.type === "password";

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
    // 5. 帳號及密碼驗證規則
    // ==============================

    function normalizeUsername(username) {

        return username.trim().toLowerCase();
    }

    function isValidUsername(username) {

        return /^[a-z0-9_]{4,30}$/.test(username);
    }

    function isValidPassword(password) {

        const length = Array.from(password).length;

        return length >= 12 && length <= 1024;
    }

    // ==============================
    // 6. 展示用帳號暫存
    // 僅供前端測試，不是正式帳號系統
    // ==============================

    function demoAccountKey(username) {

        return "reversefly_demo_account_" + username;
    }

    async function hashDemoPassword(username, password) {

        const data = new TextEncoder().encode(
            username + ":" + password
        );

        const buffer = await crypto.subtle.digest(
            "SHA-256",
            data
        );

        return Array.from(new Uint8Array(buffer))
            .map(byte => byte.toString(16).padStart(2, "0"))
            .join("");
    }

    async function registerDemoAccount(username, password) {

        const key = demoAccountKey(username);

        if (
            username === "test1234" ||
            sessionStorage.getItem(key) !== null
        ) {

            throw new Error("此帳號已被註冊");
        }

        const passwordHash = await hashDemoPassword(
            username,
            password
        );

        sessionStorage.setItem(key, passwordHash);
    }

    async function verifyDemoAccount(username, password) {

        // 保留原本的固定測試帳號

        if (
            username === "test1234" &&
            password === "Test12345678"
        ) {

            return true;
        }

        const savedHash = sessionStorage.getItem(
            demoAccountKey(username)
        );

        if (savedHash === null) {

            return false;
        }

        const passwordHash = await hashDemoPassword(
            username,
            password
        );

        return savedHash === passwordHash;
    }

    // ==============================
    // 7. 登入功能
    // ==============================

    if (loginForm) {

        loginForm.addEventListener(
            "submit",
            async event => {

                event.preventDefault();

                hideMessage();

                const username = normalizeUsername(
                    $("username").value
                );

                const password = $("password").value;

                if (!username) {

                    showMessage("請輸入使用者帳號");
                    return;
                }

                if (!password) {

                    showMessage("請輸入密碼");
                    return;
                }

                const submitButton =
                    loginForm.querySelector(
                        '[type="submit"]'
                    );

                if (submitButton.disabled) return;

                submitButton.disabled = true;
                submitButton.textContent = "登入中...";

                try {

                    // 展示模式登入

                    if (API.DEMO_MODE) {

                        const valid = await verifyDemoAccount(
                            username,
                            password
                        );

                        if (!valid) {

                            showMessage(
                                "帳號尚未註冊或帳號密碼錯誤"
                            );

                            return;
                        }

                    } else {

                        // 正式後端登入

                        await API.request(
                            API.ENDPOINTS.login,
                            "POST",
                            {
                                username,
                                password
                            }
                        );
                    }

                    sessionStorage.setItem("rf_username", username);

                    loginForm.reset();

                    window.location.href =
                        API.pageURL("home");

                } catch (error) {

                    showMessage(
                        error.message ||
                        "登入失敗，請稍後再試"
                    );

                } finally {

                    submitButton.disabled = false;
                    submitButton.textContent = "登入";
                }
            }
        );
    }

    // ==============================
    // 8. 註冊功能
    // ==============================

    if (registerForm) {

        registerForm.addEventListener(
            "submit",
            async event => {

                event.preventDefault();

                const submitButton =
                    registerForm.querySelector(
                        '[type="submit"]'
                    );

                if (submitButton.disabled) return;

                hideMessage();

                const username = normalizeUsername(
                    $("username").value
                );

                const password =
                    $("password").value;

                const confirmPassword =
                    $("confirm-password").value;

                // 檢查帳號格式

                if (!isValidUsername(username)) {

                    showMessage(
                        "帳號須為 4～30 個英文字母、數字或底線"
                    );

                    return;
                }

                // 檢查密碼長度

                if (!isValidPassword(password)) {

                    showMessage(
                        "密碼長度須介於 12～1024 個字元"
                    );

                    return;
                }

                // 檢查確認密碼

                if (password !== confirmPassword) {

                    showMessage(
                        "兩次輸入的密碼不一致"
                    );

                    return;
                }

                submitButton.disabled = true;

                submitButton.textContent =
                    "建立帳號中...";

                try {

                    if (API.DEMO_MODE) {

                        // 暫存展示用帳號

                        await registerDemoAccount(
                            username,
                            password
                        );

                    } else {

                        // 正式後端註冊

                        await API.request(
                            API.ENDPOINTS.register,
                            "POST",
                            {
                                username,
                                password
                            }
                        );
                    }

                    registerForm.reset();

                    // 顯示上方成功通知

                    showSuccessToast(
                        API.DEMO_MODE
                            ? "帳號建立成功（展示測試）！"
                            : "帳號建立成功！",

                        "即將自動返回登入頁面"
                    );

                    submitButton.textContent =
                        "即將返回登入頁面...";

                    // 停留 2 秒

                    await new Promise(
                        resolve => setTimeout(resolve, 2000)
                    );

                    // 自動跳回登入頁面

                    window.location.replace(
                        API.pageURL("login")
                    );

                } catch (error) {

                    showMessage(
                        error.message ||
                        "帳號建立失敗，請稍後再試"
                    );

                    submitButton.disabled = false;

                    submitButton.textContent =
                        "建立帳號";
                }
            }
        );
    }


    // ==============================
    // 9. 註冊表單即時驗證
    // ==============================

    if (registerForm) {

        const usernameInput = $("username");
        const passwordInput = $("password");
        const confirmInput = $("confirm-password");

        // 停用瀏覽器預設的表單錯誤視窗
        // 改由自訂程式顯示欄位錯誤

        registerForm.noValidate = true;

        // 更新密碼提示文字

        passwordInput.placeholder = "至少 12 個字元";
        passwordInput.minLength = 12;

        // 允許偵測超過字數限制的輸入

        usernameInput.removeAttribute("maxlength");
        passwordInput.removeAttribute("maxlength");
        confirmInput.removeAttribute("maxlength");

        // 記錄使用者操作過的欄位

        const touchedFields = new Set();

        // ==============================
        // 建立欄位專屬錯誤提示
        // ==============================

        function createFieldError(input) {

            const errorId = input.id + "-error";

            let error = $(errorId);

            if (!error) {

                error = document.createElement("div");

                error.id = errorId;

                error.className = "field-error";

                error.hidden = true;

                error.setAttribute("aria-live", "polite");

                const parent = input.parentElement;

                // 避免錯誤文字出現在密碼顯示按鈕旁邊

                if (
                    parent !== registerForm &&
                    parent.querySelector(".toggle-password")
                ) {

                    parent.insertAdjacentElement(
                        "afterend",
                        error
                    );

                } else {

                    input.insertAdjacentElement(
                        "afterend",
                        error
                    );
                }
            }

            const descriptions = (
                input.getAttribute("aria-describedby") || ""
            ).split(/\s+/).filter(Boolean);

            if (!descriptions.includes(errorId)) {

                descriptions.push(errorId);
            }

            input.setAttribute(
                "aria-describedby",
                descriptions.join(" ")
            );

            return error;
        }

        const usernameError = createFieldError(
            usernameInput
        );

        const passwordError = createFieldError(
            passwordInput
        );

        const confirmError = createFieldError(
            confirmInput
        );

        // ==============================
        // 顯示紅框與錯誤文字
        // ==============================

        function setFieldError(input, errorElement, text) {

            input.classList.add("field-invalid");

            input.setAttribute("aria-invalid", "true");

            errorElement.textContent = text;

            errorElement.hidden = false;
        }

        // ==============================
        // 清除紅框與錯誤文字
        // ==============================

        function clearFieldError(input, errorElement) {

            input.classList.remove("field-invalid");

            input.removeAttribute("aria-invalid");

            errorElement.textContent = "";

            errorElement.hidden = true;
        }

        // ==============================
        // 驗證使用者帳號
        // ==============================

        function validateUsernameField() {

            const username = normalizeUsername(
                usernameInput.value
            );

            const length = Array.from(username).length;

            if (!username) {

                setFieldError(
                    usernameInput,
                    usernameError,
                    "請輸入使用者帳號。"
                );

                return false;
            }

            if (!/^[a-z0-9_]+$/.test(username)) {

                setFieldError(
                    usernameInput,
                    usernameError,
                    "帳號只能包含英文字母、數字或底線。"
                );

                return false;
            }

            if (length < 4) {

                setFieldError(
                    usernameInput,
                    usernameError,
                    `帳號至少需要 4 個字元，目前只有 ${length} 個。`
                );

                return false;
            }

            if (length > 30) {

                setFieldError(
                    usernameInput,
                    usernameError,
                    `帳號最多只能有 30 個字元，目前有 ${length} 個。`
                );

                return false;
            }

            clearFieldError(
                usernameInput,
                usernameError
            );

            return true;
        }

        // ==============================
        // 驗證密碼
        // ==============================

        function validatePasswordField() {

            const password = passwordInput.value;

            const length = Array.from(password).length;

            if (!password) {

                setFieldError(
                    passwordInput,
                    passwordError,
                    "請輸入密碼。"
                );

                return false;
            }

            if (length < 12) {

                setFieldError(
                    passwordInput,
                    passwordError,
                    `密碼至少需要 12 個字元，還差 ${12 - length} 個字元。`
                );

                return false;
            }

            if (length > 1024) {

                setFieldError(
                    passwordInput,
                    passwordError,
                    "密碼最多只能有 1024 個字元。"
                );

                return false;
            }

            clearFieldError(
                passwordInput,
                passwordError
            );

            return true;
        }

        // ==============================
        // 驗證確認密碼
        // ==============================

        function validateConfirmField() {

            const password = passwordInput.value;

            const confirmPassword = confirmInput.value;

            if (!confirmPassword) {

                setFieldError(
                    confirmInput,
                    confirmError,
                    "請再次輸入密碼。"
                );

                return false;
            }

            if (password !== confirmPassword) {

                setFieldError(
                    confirmInput,
                    confirmError,
                    "兩次輸入的密碼不一致。"
                );

                return false;
            }

            clearFieldError(
                confirmInput,
                confirmError
            );

            return true;
        }

        // ==============================
        // 監聽使用者帳號輸入
        // ==============================

        usernameInput.addEventListener("input", () => {

            touchedFields.add("username");

            validateUsernameField();
        });

        usernameInput.addEventListener("blur", () => {

            touchedFields.add("username");

            validateUsernameField();
        });

        // ==============================
        // 監聽密碼輸入
        // ==============================

        passwordInput.addEventListener("input", () => {

            touchedFields.add("password");

            validatePasswordField();

            // 如果確認密碼已經輸入過
            // 修改原本密碼時也要重新比對

            if (
                confirmInput.value ||
                touchedFields.has("confirm-password")
            ) {

                validateConfirmField();
            }
        });

        passwordInput.addEventListener("blur", () => {

            touchedFields.add("password");

            validatePasswordField();
        });

        // ==============================
        // 監聽確認密碼輸入
        // ==============================

        confirmInput.addEventListener("input", () => {

            touchedFields.add("confirm-password");

            validateConfirmField();
        });

        confirmInput.addEventListener("blur", () => {

            touchedFields.add("confirm-password");

            validateConfirmField();
        });

        // ==============================
        // 送出表單前最後確認
        // ==============================

        registerForm.addEventListener(

            "submit",

            event => {

                touchedFields.add("username");
                touchedFields.add("password");
                touchedFields.add("confirm-password");

                const usernameValid =
                    validateUsernameField();

                const passwordValid =
                    validatePasswordField();

                const confirmValid =
                    validateConfirmField();

                if (
                    !usernameValid ||
                    !passwordValid ||
                    !confirmValid
                ) {

                    event.preventDefault();

                    event.stopImmediatePropagation();

                    // 將游標移至第一個錯誤欄位

                    if (!usernameValid) {

                        usernameInput.focus();

                    } else if (!passwordValid) {

                        passwordInput.focus();

                    } else {

                        confirmInput.focus();
                    }
                }
            },

            true
        );

        // ==============================
        // 註冊成功清除表單驗證狀態
        // ==============================

        registerForm.addEventListener("reset", () => {

            touchedFields.clear();

            clearFieldError(
                usernameInput,
                usernameError
            );

            clearFieldError(
                passwordInput,
                passwordError
            );

            clearFieldError(
                confirmInput,
                confirmError
            );
        });
    }


})();
