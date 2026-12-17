
(() => {

    const API = window.ReverseFlyAPI;

    const $ = id => document.getElementById(id);


    // ==============================
    // 1. 錯誤類型與改善建議
    // ==============================

    const ERROR_INFO = {

        low_raise: {
            title: "手臂抬舉幅度不足",
            advice: "在舒適且無痛的範圍內，緩慢增加手臂抬舉幅度。"
        },

        over_raise: {
            title: "水平外展超過上限",
            advice: "請對照本次訓練的水平外展評分範圍。"
        },

        unstable_torso: {
            title: "軀幹不穩定",
            advice: "保持上半身前傾姿勢穩定，避免借助身體晃動抬起手臂。"
        },

        elbow_angle: {
            title: "手肘角度不適當",
            advice: "維持手肘自然微彎，避免過度彎曲或刻意鎖死手肘。"
        },

        elbow_too_bent: {
            title: "手肘彎曲過多",
            advice: "維持手肘自然微彎，避免過度彎曲。"
        },
        elbow_too_straight: {
            title: "手肘過度伸直",
            advice: "保持手肘自然微彎，避免刻意鎖死。"
        },
        too_fast: {
            title: "動作速度過快",
            advice: "放慢抬舉與下放速度，保持動作平穩。"
        }

    };


    // ==============================
    // 2. 工具函式
    // ==============================

    function formatTime(seconds) {
        if (!Number.isFinite(seconds)) return '—';

        const minutes = Math.floor(seconds / 60);

        const remainder = seconds % 60;

        return String(minutes).padStart(2, "0")
            + ":"
            + String(remainder).padStart(2, "0");

    }


    function setText(id, value) {

        $(id).textContent = value;

    }


    function showMessage(text) {

        setText("summary-message", text);

        $("summary-message").hidden = false;

    }


    // ==============================
    // 3. 讀取本次訓練資料
    // ==============================

    function getTrainingResult() {

        const localPreview = ["127.0.0.1", "localhost"].includes(window.location.hostname)
            && ["8002", "8003"].includes(window.location.port)
            && window.location.pathname === "/summary"
            && new URLSearchParams(window.location.search).get("preview") === "1";
        if (!API?.DEMO_MODE && !localPreview) return null;

        const params = new URLSearchParams(
            window.location.hash.slice(1)
        );


        function readNumber(key, min, max) {

            const raw = params.get(key);

            if (
                raw === null
                || raw.trim() === ""
            ) {
                return null;
            }

            const value = Number(raw);

            return Number.isSafeInteger(value)
                && value >= min
                && value <= max
                ? value
                : null;

        }


        // 基本訓練資料

        const result = {

            target_sets:
                readNumber("target_sets", 1, 10),

            target_reps:
                readNumber("target_reps", 1, 50),

            completed_sets:
                readNumber("completed_sets", 0, 10),

            total_reps:
                readNumber("total_reps", 0, 500),

            training_seconds:
                readNumber(
                    "training_seconds",
                    0,
                    Number.MAX_SAFE_INTEGER
                )

        };


        // 確認基本資料完整

        if (
            Object.values(result).some(
                v => v === null
            )
        ) {
            return null;
        }


        if (
            result.total_reps >
                result.target_sets * result.target_reps

            || result.completed_sets >
                result.target_sets

            || Math.floor(
                result.total_reps / result.target_reps
            ) !== result.completed_sets
        ) {
            return null;
        }


        // ==========================
        // 新增：動作品質分析數據
        // ==========================

        const rawWeight = params.get("dumbbell_weight_kg");
        const weight = rawWeight === null || rawWeight.trim() === "" ? NaN : Number(rawWeight);
        result.dumbbell_weight_kg = Number.isFinite(weight) && weight >= 0 && weight <= 100
            && Math.abs(weight * 10 - Math.round(weight * 10)) < 1e-8 ? weight : null;
        result.analysis_source = params.get("analysis_source");
        result.analysis_failed = params.get("analysis_failed") === "1";

        const correct = readNumber(
            "correct_reps",
            0,
            result.total_reps
        );

        const incorrect = readNumber(
            "incorrect_reps",
            0,
            result.total_reps
        );

        const unreadable = readNumber(
            "unreadable_reps",
            0,
            result.total_reps
        );


        result.quality = null;


        // 確認三種動作分類加總正確

        if (
            [correct, incorrect, unreadable]
                .every(v => v !== null)

            && correct + incorrect + unreadable
                === result.total_reps
        ) {

            result.quality = {
                correct,
                incorrect,
                unreadable
            };

        }


        // ==========================
        // 新增：讀取錯誤類型統計
        // ==========================

        result.error_counts = null;

        const rawErrors = params.get(
            "error_counts"
        );


        if (
            result.quality
            && rawErrors !== null
        ) {

            try {

                const parsed = JSON.parse(
                    rawErrors
                );


                if (
                    parsed
                    && typeof parsed === "object"
                    && !Array.isArray(parsed)
                ) {

                    const entries = Object.entries(
                        parsed
                    );


                    const valid = entries.every(
                        ([key, count]) =>

                            Object.hasOwn(
                                ERROR_INFO, key
                            )

                            && Number.isSafeInteger(count)

                            && count >= 0

                            && count <= incorrect
                    );


                    const sum = entries.reduce(
                        (n, [, count]) => n + count,
                        0
                    );


                    if (
                        valid
                        && sum >= incorrect
                    ) {

                        result.error_counts = parsed;

                    }

                }

            } catch (error) {

                console.warn(
                    "錯誤類型資料格式不正確",
                    error
                );

            }

        }


        return result;

    }


    // ==============================
    // 4. 顯示基本訓練成果
    // ==============================

    function displayResult(result) {

        if (!result) {

            setText(
                "summary-title",
                "尚無訓練結果"
            );

            showMessage(
                "請先完成一次訓練，再進入成果分析頁面。"
            );

            return;

        }


        const weight = result.dumbbell_weight_kg;
        const kg = v => !Number.isFinite(v) ? "--" : `${Math.round(v * 10) / 10} kg`;
        setText("summary-weight", weight === null ? "--" : kg(weight));
        setText("summary-volume", result.session_id ? kg(result.training_volume_kg)
            : weight === null ? "--" : kg(weight * 2 * result.total_reps));
        setText("result-source", result.session_id
            ? (result.source === 'live' ? '即時訓練' : result.source === 'video' ? '錄影分析' : '歷史訓練') + ' · ' + result.training_date + ' · 已儲存至歷史紀錄'
            : '本機成果預覽');
        if (result.session_id) {
            $('attempts').hidden = !result.reps?.length;
            const rules = result.thresholds;
            setText('saved-criteria', !rules ? '歷史評分門檻未知。' : rules.exercise === 'bent_over_reverse_fly'
                ? `站姿俯身 · 手肘 ${rules.elbow_min}–${rules.elbow_max}° · 水平外展 ${rules.lift_min}–${rules.rules.upper_arm.max}° · 理想率 ${result.ideal_rate == null ? '—' : result.ideal_rate+'%'}`
                : `本次評分使用雙側手肘內夾角 ${rules.elbow_min}–${rules.elbow_max}°，雙側上臂外展投影角至少 ${rules.lift_min}°。`);
            const angle = n => !Number.isFinite(n) ? '—' : n.toFixed(2)+'°';
            const q = result.quality_index;
            if (result.has_motion) {
                const link = document.createElement("a");
                link.href = "/motion?id=" + result.session_id;
                link.textContent = result.file_hash ? "真人疊圖與 3D 回放 ›" : "3D 動作回放 ›";
                link.style.cssText="display:block;width:fit-content;background:#103f53;color:white;border-radius:14px;padding:14px 20px;margin:12px 0";
                $("attempt-list").append(link);
            }
            if (q) {
                const names = {hinge:'髖穩定',pause:'頂點停頓',lowering:'下放',elbow:'手肘控制',upper_arm:'幅度',symmetry:'對稱',torso:'軀幹穩定',velocity:'速度一致性',consistency:'幅度一致性',wavelet:'頻譜相似度'};
                const box = document.createElement('p');
                box.className = 'report-note';
                box.textContent = `實驗品質分數 ${q.score} / 100（可用權重 ${q.coverage}%） · ` +
                    Object.entries(q.components).map(([k,v]) => names[k] + ' ' + (v ?? '資料不足')).join(' · ');
                $('attempt-list').append(box);
            }
            for (const rep of result.reps ?? []) {
                const line = document.createElement('article');
                line.className = 'attempt ' + rep.status;
                const title = document.createElement('strong');
                const verdict = rep.grade ?? {correct:'合格', incorrect:'未達標', unreadable:'無法評估'}[rep.status];
                title.textContent = '第 '+(rep.set_number ?? '—')+' 組 · 累計第 '+(rep.rep ?? '—')+' 下 · '+(verdict ?? '未知')+(rep.rep_score == null ? '' : ' · '+rep.rep_score+' 分');
                const angles = document.createElement('p');
                const label = {
                    torso_transverse_horizontal_abduction_atan2: '頂點水平外展',
                    shoulder_axis_outward_projection_asin: '頂點肩軸投影'
                }[rep.peak_angle_definition] ?? '頂點角度（公式未知）';
                angles.textContent = '手肘（左／右） '+angle(rep.left?.elbow)+' ／ '+angle(rep.right?.elbow)+
                    '　'+label+'（左／右） '+angle(rep.left?.lift)+' ／ '+angle(rep.right?.lift);
                const why = document.createElement('p');
                why.textContent = [rep.levels, ...(rep.errors ?? []).map(code => ERROR_INFO[code]?.title ?? code), ...(rep.notes ?? [])].filter(Boolean).join('、');
                line.append(title,angles,why);
                $('attempt-list').append(line);
            }
        }
        if (!result.target_sets || !result.target_reps) {
            setText('summary-title', result.source === 'video' ? '本次錄影分析' : '訓練摘要');
            setText('completed-sets',result.completed_sets+' 組');
            setText('total-reps', result.total_reps+' 下');
            setText('training-time',formatTime(result.training_seconds));
            setText('completion-rate','—');
            setText('progress-text','未設定完整目標');
            setText('completion-message','合格率依可評估的動作計算。');
            $('completion-progress').hidden = true;
            displayQuality(result);
            return;
        }

        // 預計總動作次數

        const targetTotal =
            result.target_sets
            * result.target_reps;


        // 訓練目標完成率

        const completionRate =
            result.total_reps
            / targetTotal
            * 100;


        const percentText =
            completionRate.toFixed(1) + "%";


        // 完成組數

        setText(
            "completed-sets",
            `${result.completed_sets} / ${result.target_sets} 組`
        );


        // 完成次數

        setText(
            "total-reps",
            `${result.total_reps} / ${targetTotal} 下`
        );


        // 訓練時間

        setText(
            "training-time",
            formatTime(result.training_seconds)
        );


        // 目標完成率

        setText(
            "completion-rate",
            percentText
        );


        // 進度條

        $("completion-progress").value =
            completionRate;

        setText(
            "progress-text",
            percentText
        );


        // 訓練完成提示

        if (
            result.completed_sets
            === result.target_sets && result.total_reps >= targetTotal
        ) {

            setText(
                "summary-title",
                "成功完成本次訓練！"
            );

            setText(
                "completion-message",
                "已完成本次設定的所有訓練目標。"
            );

        } else {

            setText(
                "summary-title",
                "本次訓練結束！"
            );

            setText(
                "completion-message",
                `本次共完成 ${result.total_reps} 下，原訂目標為 ${targetTotal} 下。`
            );

        }


        // 顯示動作品質分析

        displayQuality(result);

    }


    // ==============================
    // 5. 顯示動作品質分析
    // ==============================

    function displayQuality(result) {

        const note = document.querySelector(
            ".quality-layout + .report-note"
        );


        // 尚未收到完整品質分析資料

        if (!result.quality) {

            if (note) {

                note.textContent =
                    "尚未收到完整的動作品質資料，請使用新版訓練頁面。";

            }

            displayErrors(result);

            return;

        }


        const {
            correct,
            incorrect,
            unreadable
        } = result.quality;


        // 可判讀動作總數

        const judged =
            correct + incorrect;


        // 全部動作總數

        const total =
            result.total_reps;


        // ==========================
        // 計算正確率及錯誤率
        // ==========================

        const accuracy = judged

            ? (correct / judged * 100)
                .toFixed(1) + "%"

            : "--";


        const errorRate = judged

            ? (incorrect / judged * 100)
                .toFixed(1) + "%"

            : "--";


        // 正確動作

        setText(
            "correct-reps",
            `${correct} 下`
        );


        // 錯誤動作

        setText(
            "incorrect-reps",
            `${incorrect} 下`
        );


        // 無法判讀

        setText(
            "unreadable-reps",
            `${unreadable} 下`
        );


        // 動作錯誤率

        setText(
            "error-rate",
            errorRate
        );


        // 動作正確率

        setText(
            "accuracy",
            accuracy
        );


        // ==========================
        // 圓環圖圖例
        // ==========================

        setText(
            "chart-correct",
            `${correct} 下`
        );

        setText(
            "chart-incorrect",
            `${incorrect} 下`
        );

        setText(
            "chart-unreadable",
            `${unreadable} 下`
        );


        // ==========================
        // 圓環圖顏色及比例
        // ==========================

        if (total > 0) {

            const greenEnd =
                correct / total * 100;

            const pinkEnd =
                (correct + incorrect)
                / total * 100;


            $("quality-chart").style.background =

                `conic-gradient(var(--green) 0% ${greenEnd}%, `

                + `var(--pink) ${greenEnd}% ${pinkEnd}%, `

                + `#D9DFDD ${pinkEnd}% 100%)`;

        }


        // 分析說明

        if (note) {

            note.textContent = judged

                ? `本次可判讀 ${judged} 下，無法判讀 ${unreadable} 下。圓環圖以總動作次數為分母；正確率與錯誤率不包含無法判讀動作。判定依目前測試規則。`

                : "本次沒有可判讀的動作，暫不計算正確率及錯誤率。";

        }


        // 顯示錯誤分析與改善建議

        displayErrors(result);

    }


    // ==============================
    // 6. 錯誤動作與改善建議
    // ==============================

    function displayErrors(result) {

        const list = $("error-list");

        list.replaceChildren();


        function addNote(text) {

            const p = document.createElement("p");

            p.className = "report-note";

            p.textContent = text;

            list.appendChild(p);

        }


        // 尚未收到完整錯誤統計

        if (
            !result.quality
            || result.error_counts === null
        ) {

            addNote(
                "尚未取得完整的錯誤類型統計。"
            );

            return;

        }


        // 依照錯誤發生次數排序

        const entries = Object.entries(
            result.error_counts
        )

            .filter(
                ([, count]) => count > 0
            )

            .sort(
                (a, b) => b[1] - a[1]
            );


        // 沒有偵測到錯誤

        if (!entries.length) {

            addNote(

                result.quality.correct
                + result.quality.incorrect > 0

                    ? "本次可判讀動作未偵測到規則定義的錯誤。"

                    : "本次沒有可判讀的動作，暫無改善分析。"

            );

            return;

        }


        // 建立錯誤分析卡片

        for (const [code, count] of entries) {

            const info = ERROR_INFO[code] ?? {title:code, advice:'請對照逐下判定。'};


            const item = document.createElement(
                "div"
            );

            item.className = "report-card";


            // 錯誤類型及次數

            const title = document.createElement(
                "strong"
            );

            title.textContent =
                `${info.title}｜${count} 次`;


            // 改善建議

            const advice = document.createElement(
                "p"
            );

            advice.className = "report-note";

            advice.textContent =
                info.advice;


            item.append(title, advice);

            list.appendChild(item);

        }


        addNote(
            "同一下動作可能同時出現多種錯誤，因此各類錯誤次數相加可能大於錯誤動作總數。以上為初步辨識建議，非專業動作評估。"
        );

    }


    // ==============================
    // 7. 初始化
    // ==============================

    // 找不到紀錄時只留下錯誤訊息與導覽按鈕，不顯示「訓練結束」與空白數值
    function showMissing(message) {
        const main = document.querySelector('.summary-container');
        for (const section of main.children) {
            if (!section.matches('.summary-header, #result-source, .summary-actions')) {
                section.style.display = 'none';
            }
        }
        setText('result-source', message);
    }

    const sid = new URLSearchParams(location.search).get('id');
    if (sid && /^\d+$/.test(sid)) {
        window.addEventListener('DOMContentLoaded', async () => {
            try {
                const result = await API.request('/api/history/' + sid);
                if (result.session_id !== Number(sid)) throw new Error('紀錄編號不符');
                displayResult(result);
                window.ReverseFlyW8.renderReport(result);
            } catch (error) {
                showMissing('報告載入失敗，' + error.message + '。請從歷史訓練紀錄重新開啟。');
            }
        });
    } else {
        const preview = getTrainingResult();
        if (preview) {
            displayResult(preview);
        } else {
            window.addEventListener('DOMContentLoaded', () =>
                showMissing('找不到要顯示的訓練紀錄，請從歷史訓練紀錄開啟報告。'));
        }
    }
})();
