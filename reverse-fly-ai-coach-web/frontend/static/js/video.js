"use strict";

const form = document.querySelector("#video-form");
const recording = document.querySelector("#recording");
const submit = document.querySelector("#analyze-video");
const statusText = document.querySelector("#upload-status");
const preview = document.querySelector("#recording-preview");
const results = document.querySelector("#video-results");
const rows = document.querySelector("#rep-results");
const tableContainer = document.querySelector("#rep-table-container");
const emptyResults = document.querySelector("#empty-results");
const statusLabels = { correct: "合格", incorrect: "未達標", unreadable: "無法評估" };
let previewUrl = null;

recording.addEventListener("change", () => {
    if (previewUrl !== null) {
        URL.revokeObjectURL(previewUrl);
    }
    previewUrl = recording.files.length ? URL.createObjectURL(recording.files[0]) : null;
    if (previewUrl === null) {
        preview.removeAttribute("src");
    } else {
        preview.src = previewUrl;
    }
    preview.load();
    preview.hidden = previewUrl === null;
    results.hidden = true;
    statusText.textContent = "";
});

preview.addEventListener("loadedmetadata", () => {
    rows.querySelectorAll("button").forEach((button) => { button.disabled = false; });
});

function addMeasureCell(row, value, passed) {
    const cell = row.insertCell();
    cell.textContent = value === null ? "—" : `${value.toFixed(1)}°`;
    const label = document.createElement("small");
    label.textContent = passed === null ? "無法評估" : passed ? "達標" : "未達標";
    if (passed === false) label.className = "video-incorrect";
    cell.append(label);
}

function renderResults(result) {
    document.querySelector("#pass-rate").textContent =
        result.pass_rate === null ? "無可評估次數" : `${result.pass_rate.toFixed(1)}%`;
    document.querySelector("#score-detail").textContent =
        `完成 ${result.total_reps} 下 · 合格 ${result.passed_reps} / 可評估 ${result.scored_reps} 下` +
        ` · 無法評估 ${result.unreadable_reps} 下`;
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
        addMeasureCell(row, rep.left.elbow, rep.left.elbow_passed);
        addMeasureCell(row, rep.right.elbow, rep.right.elbow_passed);
        addMeasureCell(row, rep.left.lift, rep.left.lift_passed);
        addMeasureCell(row, rep.right.lift, rep.right.lift_passed);
        const verdict = row.insertCell();
        verdict.textContent = statusLabels[rep.status];
        verdict.className = `video-${rep.status}`;
        if (rep.tracking_lost) {
            const reason = document.createElement("small");
            reason.textContent = "骨架追蹤中斷";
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

form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const file = recording.files[0];
    if (!file) return;
    if (file.size > 100 * 1024 * 1024) {
        statusText.textContent = "影片檔案大小上限為 100 MB。";
        return;
    }

    const body = new FormData(form);
    recording.disabled = true;
    submit.disabled = true;
    results.hidden = true;
    statusText.textContent = "正在分析影片，請稍候…";
    try {
        const response = await fetch(form.action, { method: "POST", body });
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.error || "分析失敗，請更換影片後再試。");
        renderResults(payload);
        statusText.textContent = "分析完成。";
    } catch (error) {
        statusText.textContent = error instanceof SyntaxError
            ? "未收到分析結果，請重試。"
            : error.message || "分析失敗，請重試。";
    } finally {
        recording.disabled = false;
        submit.disabled = false;
    }
});
