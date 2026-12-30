(() => {
    'use strict';
    const $ = id => document.getElementById(id);
    const input = $('video-file'), preview = $('video-preview'), drop = $('video-drop');
    const selected = $('video-selected'), status = $('video-status');
    const stepButtons = document.querySelectorAll('.video-field-controls button[data-target]');
    function setTrainingFieldsDisabled(disabled) {
        ['video-sets','video-reps','video-weight','video-save'].forEach(id => $(id).disabled = disabled);
        stepButtons.forEach(button => button.disabled = disabled);
    }
    stepButtons.forEach(button => button.addEventListener('click', () => {
        const field = $(button.dataset.target);
        if (field.disabled) return;
        const min = Number(field.min), max = Number(field.max);
        const delta = Number(button.dataset.change);
        // Optional blank values remain blank until the user deliberately adjusts them.
        const current = field.valueAsNumber;
        const next = Number.isFinite(current) ? current + delta :
            field.id === 'video-weight' ? Math.max(min, delta) : min;
        const clamped = Math.max(min, Math.min(max, next));
        field.value = String(field.id === 'video-weight' ? Math.round(clamped * 10) / 10 : Math.round(clamped));
        field.dispatchEvent(new Event('input', {bubbles: true}));
    }));

    const isRender = window.location.hostname.endsWith(".onrender.com");
    const maxMB = isRender ? 20 : 100;
    const maxBytes = maxMB * 1024 * 1024;
    const maxSeconds = isRender ? 30 : 120;

        if (isRender) {
            $("video-limit-note").textContent =
            "MP4、MOV、AVI、WebM；20 MB 以內、建議一組動作且不超過 30 秒。";
        }
    const note = $('threshold-note');
    function showCriteria(rules) {
        note.textContent = `雙側手肘內夾角 ${rules.elbow_min}–${rules.elbow_max}°（屈曲 ${180-rules.elbow_max}–${180-rules.elbow_min}°），站姿俯身雙側水平外展 ${rules.lift_min}–${rules.rules.upper_arm.max}°。建議片頭雙臂垂下並穩定俯身 2 秒。軀幹持續偏移會限制分級。四項各占 25%，有疑慮最高為可以，單項不合格則整下不合格。理想與可以計入合格，有疑慮與不合格不計入合格。無法評估的次數不列入合格率。`;
    }
    fetch('/api/thresholds', {cache:'no-store'}).then(r => {
        if (!r.ok) throw new Error();
        return r.json();
    }).then(showCriteria).catch(() => {note.textContent = '無法讀取評分門檻，請重新整理。';});
    let uploadId, viewer, report, previewMotion;
    const watch = $('watch-sync'), replaySection = $('video-replay');
    const replayHost = $('replay-frame-host'), replayStatus = $('replay-status');
    let replayFrame = null;
    function closeReplay(restoreFocus = false) {
        viewer = null;
        if (replayFrame) replayFrame.remove();
        replayFrame = null;
        replaySection.hidden = true;
        replayStatus.hidden = true;
        watch.setAttribute('aria-expanded', 'false');
        if (restoreFocus && !watch.hidden) watch.focus();
    }
    watch.onclick = () => {
        if (watch.hidden || !activeFile || !report) return;
        if (replayFrame) {
            replaySection.scrollIntoView({block:'start', behavior:'smooth'});
            return;
        }
        preview.pause();
        replaySection.hidden = false;
        replayStatus.hidden = false;
        replayStatus.textContent = '正在載入 3D 回放…';
        const frame = document.createElement('iframe');
        frame.className = 'video-replay-frame';
        frame.title = '真人疊圖與 3D 回放';
        frame.src = '/motion?id=' + encodeURIComponent(report) + '&embed=video';
        frame.addEventListener('load', () => {
            if (replayFrame !== frame) return;
            try {
                if (frame.contentWindow.location.pathname === '/motion') {
                    replayStatus.hidden = true;
                    return;
                }
            } catch (_) { /* Unexpected external navigation. */ }
            viewer = null;
            frame.remove();
            replayFrame = null;
            watch.setAttribute('aria-expanded', 'false');
            replayStatus.textContent = '回放未能載入，請確認登入狀態後再試。';
            replayStatus.hidden = false;
        });
        replayFrame = frame;
        replayHost.append(frame);
        viewer = frame.contentWindow;
        watch.setAttribute('aria-expanded', 'true');
        $('close-replay').focus({preventScroll:true});
        replaySection.scrollIntoView({block:'start', behavior:'smooth'});
    };
    $('close-replay').onclick = () => closeReplay(true);
    window.addEventListener('message', e => {
        if (e.origin !== location.origin || !viewer || e.source !== viewer || !replayFrame) return;
        if (e.data === 'source-' + report && activeFile) {
            viewer.postMessage({file:activeFile, motion:previewMotion}, location.origin);
        } else if (e.data?.type === 'video-replay-height' && Number.isFinite(e.data.height) && e.data.height >= 0) {
            replayFrame.style.height = Math.max(64, Math.min(30000, Math.ceil(e.data.height) + 2)) + 'px';
            replayStatus.hidden = true;
        }
    });
    let objectURL = null, activeFile = null;
    function message(text, error = false) {
        status.textContent = text;
        status.dataset.error = String(error);
    }
    function clear() {
        closeReplay();
        report = previewMotion = activeFile = null;
        $('watch-sync').hidden=true;
        $('video-save').checked = false;
        $('open-report').hidden = true;
        results.hidden = true;
        setTrainingFieldsDisabled(false);
        submit.disabled = true;
        $('progress').textContent = '';
        preview.pause();
        preview.removeAttribute('src');
        preview.load();
        if (objectURL) URL.revokeObjectURL(objectURL);
        objectURL = null;
        input.value = '';
        selected.hidden = true;
        preview.hidden = true;
        $('video-name').textContent = '';
    }
    function selectFile(file) {
        clear();
        if (!file) { message('尚未選擇影片。'); return; }
        if (!/\.(mp4|mov|avi|webm)$/i.test(file.name)) { message('請選擇 MP4、MOV、AVI 或 WebM 影片。', true); return; }
        if (file.size === 0 || file.size > maxBytes) {
            message(`影片不可為空檔，單檔上限 ${maxMB} MB。`, true);
            return;
        }
        activeFile = file;
        uploadId = crypto.randomUUID();
        submit.disabled = false;
        objectURL = URL.createObjectURL(file);
        $('video-name').textContent = `${file.name}（${(file.size / 1024 / 1024).toFixed(2)} MB）`;
        selected.hidden = false;
        preview.hidden = false;
        message('正在讀取本機影片資訊…');
        preview.src = objectURL;
    }
    preview.addEventListener('loadedmetadata', () => {
        if (!activeFile || preview.getAttribute('src') !== objectURL) return;
        if (Number.isFinite(preview.duration) && preview.duration > maxSeconds) {
            clear();
            message(
                isRender
                    ? '影片超過 30 秒，請剪輯後重新選擇。'
                    : '影片超過 2 分鐘，請剪輯後重新選擇。',
                true
            );
        return;
        }

        if (!Number.isFinite(preview.duration)) { message('無法確認影片長度；目前只能預覽，尚未分析。', true); return; }
        message(`已選擇影片，長度 ${preview.duration.toFixed(1)} 秒；尚未上傳或分析。`);
    });
    preview.addEventListener('error', () => {
        if (!activeFile || preview.getAttribute('src') !== objectURL || !preview.error) return;
        preview.hidden = true;
        message('已選擇影片，但瀏覽器無法預覽此編碼；可改用 H.264 MP4。尚未上傳或分析。', true);
    });
    $('video-choose').addEventListener('click', () => input.click());
    input.addEventListener('change', () => { if (input.files.length) selectFile(input.files[0]); });
    $('video-remove').addEventListener('click', () => { clear(); message('尚未選擇影片。'); });
    for (const event of ['dragenter','dragover']) drop.addEventListener(event, e => { e.preventDefault(); drop.classList.add('dragging'); });
    drop.addEventListener('dragleave', e => { if (!drop.contains(e.relatedTarget)) drop.classList.remove('dragging'); });
    drop.addEventListener('drop', e => {
        e.preventDefault(); drop.classList.remove('dragging');
        const files = e.dataTransfer.files;
        if (files.length !== 1) { message('每次請選擇一個影片檔。', true); return; }
        selectFile(files[0]);
    });
    // Prevent an accidental file drop outside the target from navigating away.
    window.addEventListener('dragover', e => { if (Array.from(e.dataTransfer?.types || []).includes('Files')) e.preventDefault(); });
    window.addEventListener('drop', e => { if (e.dataTransfer?.files.length) e.preventDefault(); });
    window.addEventListener('pagehide', () => { if (objectURL) clear(); });
    const submit = $('analyze-video'), results = $('video-results');
    const rows = $('rep-results'), tableContainer = $('rep-table-container');
    const emptyResults = $('empty-results'), progress = $('progress');
    const statusLabels = { correct: "合格", incorrect: "未達標", unreadable: "無法評估" };
    function addMeasureCell(row, value, passed, grade) {
        const cell = row.insertCell();
        cell.textContent = value === null ? "—" : `${value.toFixed(1)}°`;
        const label = document.createElement("small");
        label.textContent = grade ?? (passed === null ? "無法評估" : passed ? "達標" : "未達標");
        if (passed === false) label.className = "video-incorrect";
        cell.append(label);
    }

    function renderResults(result) {
        document.querySelector("#pass-rate").textContent =
            result.pass_rate === null ? "無可評估次數" : `${result.pass_rate.toFixed(1)}%`;
        document.querySelector("#score-detail").textContent =
            `完成 ${result.total_reps} 下 · 合格 ${result.passed_reps} / 可評估 ${result.scored_reps} 下` +
            ` · 理想率 ${result.ideal_rate == null ? '—' : result.ideal_rate+'%'} · 無法評估 ${result.unreadable_reps} 下`;
        rows.replaceChildren();

        for (const rep of result.reps) {
            const row = rows.insertRow();
            const time = row.insertCell();
            const jump = document.createElement("button");
            jump.className = "video-jump";
            jump.type = "button";
            jump.textContent = `第 ${rep.rep} 下 · ${rep.peak.toFixed(2)} 秒`;
            jump.disabled = preview.readyState === 0;
            jump.addEventListener("click", () => {
                preview.currentTime = rep.peak;
                preview.pause();
                preview.scrollIntoView({ block: "nearest" });
            });
            time.append(jump);
            addMeasureCell(row, rep.left.elbow, rep.left.elbow_passed, rep.left.grade);
            addMeasureCell(row, rep.right.elbow, rep.right.elbow_passed, rep.right.grade);
            addMeasureCell(row, rep.left.lift, rep.left.lift_passed, rep.left.lift_grade);
            addMeasureCell(row, rep.right.lift, rep.right.lift_passed, rep.right.lift_grade);
            const verdict = row.insertCell();
            verdict.textContent = (rep.grade ?? statusLabels[rep.status]) + (rep.rep_score == null ? "" : " · "+rep.rep_score+" 分");
            verdict.className = `video-${rep.status}`;
            if (rep.notes?.length) {
                const reason = document.createElement("small");
                reason.textContent = rep.notes.join("、");
                verdict.append(reason);
            }
        }

        const hasReps = result.reps.length > 0;
        tableContainer.hidden = !hasReps;
        emptyResults.hidden = hasReps;
        emptyResults.textContent = result.readable_frames
            ? "沒有辨識到完整的一下。請保留手臂放下、抬起及放回的畫面。"
            : "影片中沒有可用的雙臂骨架，請確認雙肩和手肘都在畫面內。";
        results.hidden = false;
        document.querySelector("#results-title").focus();
    }

    submit.addEventListener('click', async () => {
        if (!activeFile || submit.disabled) return;
        for (const field of document.querySelectorAll('.video-fields input')) {
            if (!field.reportValidity()) return;
        }
        closeReplay();
        report = previewMotion = null;
        watch.hidden = true;
        $('open-report').hidden = true;
        const file = activeFile;
        const save = $('video-save').checked;
        const body = new FormData();
        body.append('video', file);
        submit.disabled = true;
        setTrainingFieldsDisabled(true);
        results.hidden = true;
        message('影片已選擇');
        progress.textContent = '正在逐幀分析，請稍候…';
        try {
            const params = new URLSearchParams({save: String(save)});
            for (const [key,id] of [['target_sets','video-sets'],['target_reps','video-reps'],['dumbbell_weight_kg','video-weight']]) {
                if ($(id).value !== '') params.set(key, $(id).value);
            }
            const response = await fetch('/api/analyze-video?' + params, {
                method:'POST', body, headers:{'X-Upload-ID': uploadId}
            });
            const data = await response.json();
            if (activeFile !== file) return;
            if (!response.ok) throw new Error(data.error || data.detail || '分析失敗');
            showCriteria(data.thresholds);
            renderResults(data);
            const saved = data.saved === true && Boolean(data.session_id);
            previewMotion = saved ? null : data.preview_motion;
            report = saved ? data.session_id : 'preview';
            $('watch-sync').hidden = saved ? !data.has_motion : !previewMotion?.clips?.length;
            $('open-report').hidden = !saved;
            if (saved) $('open-report').href='/summary?id='+data.session_id;
            const weight = $('video-weight').value;
            progress.textContent = '分析完成，點選次數可回看動作頂點。' +
                (weight === '' ? '' : ' 雙手總負重 ' + (Number(weight)*2*data.total_reps).toFixed(1) + ' kg');
            if (!saved) progress.textContent += save
                ? ' 未取得有效的完整動作，未儲存。' : ' 僅測試，未寫入歷史紀錄。';
        } catch (error) {
            if (activeFile === file) progress.textContent = '分析失敗，' + error.message;
        } finally {
            if (activeFile === file && !$('open-report').hidden && !results.hidden) {
                progress.textContent += ' 已寫入歷史紀錄。';
            } else if (activeFile === file) {
                submit.disabled = false;
                setTrainingFieldsDisabled(false);
            }
        }
    });
})();
