"""反向飛鳥 AI 教練：Gradio 互動介面（課堂展示用）。

上傳一段「站姿俯身反向飛鳥」影片，呼叫與正式網站相同的分析流程
（MediaPipe 骨架 → 3D 關節角度 → 計次與逐下評分 → Week 6 統計／Week 7 小波），
在網頁上顯示逐下判定、圖表，並提供 CSV 下載。

啟動網頁介面：
    python app.py
    # 瀏覽器開啟 http://127.0.0.1:7860

不開網頁、直接用命令列產生範例輸出（CSV 與圖表）：
    python app.py --cli demo/demo_reverse_fly.mp4 --out outputs

本程式只分析、不寫入資料庫；正式網站（含帳號、歷史紀錄、3D 回放）請見 README。
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHARED = ROOT / "shared"
MAIN_APP = ROOT / "reverse-fly-ai-coach"
sys.path[:0] = [str(SHARED), str(SHARED / "frontend"), str(MAIN_APP)]

# 本介面不儲存任何紀錄；指到暫存檔，避免動到正式網站的資料庫。
os.environ.setdefault("DATABASE_PATH", str(Path(tempfile.gettempdir()) / "reverse_fly_gradio_demo.db"))
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")  # 不回傳使用統計

import matplotlib  # noqa: E402
import matplotlib.colors  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from backend.features import features  # noqa: E402
from backend.training import recording  # noqa: E402
from thresholds import snapshot  # noqa: E402

matplotlib.rcParams["font.sans-serif"] = [
    "Microsoft JhengHei", "Noto Sans CJK TC", "PingFang TC", "Heiti TC",
    "Arial Unicode MS", "DejaVu Sans",
]
matplotlib.rcParams["axes.unicode_minus"] = False

VIDEO_TYPES = {".mp4", ".mov", ".avi", ".webm"}
MAX_BYTES = 100 * 1024 * 1024

# 與成果頁（shared/frontend/static/js/summary.js）相同的錯誤名稱
ERROR_NAMES = {
    "low_raise": "手臂抬舉幅度不足",
    "over_raise": "水平外展超過上限",
    "unstable_torso": "軀幹不穩定",
    "elbow_angle": "手肘角度不適當",
    "elbow_too_bent": "手肘彎曲過多",
    "elbow_too_straight": "手肘過度伸直",
    "too_fast": "動作速度過快",
}
JOINT_NAMES = {
    "left_elbow": "左手肘（肘內角）",
    "right_elbow": "右手肘（肘內角）",
    "left_lift": "左上臂（肩軸抬舉角，計次用）",
    "right_lift": "右上臂（肩軸抬舉角，計次用）",
}
STATUS_NAMES = {"correct": "合格", "incorrect": "未達標", "unreadable": "無法評估"}


# ──────────────────────────────
# 分析
# ──────────────────────────────

def analyze(path: str | os.PathLike) -> tuple[dict, dict]:
    """回傳（逐下結果, Week 6/7 分析）。與網站 /api/analyze-video 使用同一套程式。"""
    path = Path(path)
    if path.suffix.lower() not in VIDEO_TYPES:
        raise ValueError("請選擇 MP4、MOV、AVI 或 WebM 影片。")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("影片檔案大小上限為 100 MB。")
    result = recording(path)
    analysis = features(result.pop("samples", []), result.get("analysis_version", "unknown"))
    return result, analysis


def fmt(value, digits=1, unit=""):
    if value is None:
        return "—"
    if isinstance(value, (int, float)):
        return f"{value:.{digits}f}{unit}"
    return str(value)


def rep_rows(result: dict) -> list[list]:
    rows = []
    for rep in result.get("reps", []):
        left, right = rep.get("left") or {}, rep.get("right") or {}
        reasons = [ERROR_NAMES.get(code, code) for code in rep.get("errors") or []]
        rows.append([
            rep.get("rep"),
            fmt(rep.get("peak"), 2),
            rep.get("grade") or STATUS_NAMES.get(rep.get("status"), rep.get("status")),
            fmt(rep.get("rep_score"), 2),
            fmt(left.get("elbow")), fmt(right.get("elbow")),
            fmt(left.get("lift")), fmt(right.get("lift")),
            fmt(rep.get("torso")),
            "、".join(reasons + list(rep.get("notes") or [])),
        ])
    return rows


REP_HEADERS = ["第幾下", "頂點時間 (s)", "判定", "手臂分數", "左肘內角 (°)", "右肘內角 (°)",
               "左水平外展 (°)", "右水平外展 (°)", "軀幹偏移 P95 (°)", "說明"]


def summary_markdown(result: dict, analysis: dict) -> str:
    rules = snapshot()
    total = result.get("total_reps", 0)
    scored = result.get("scored_reps", 0)
    rate = result.get("pass_rate")
    quality = result.get("quality_index") or {}
    lines = [
        f"### 整組合格率：{fmt(rate, 1, '%') if rate is not None else '無可評估次數'}",
        f"- 完成 **{total}** 下；可評估 {scored} 下，合格 {result.get('passed_reps', 0)} 下、"
        f"未達標 {result.get('failed_reps', 0)} 下、無法評估 {result.get('unreadable_reps', 0)} 下",
        f"- 理想率 {fmt(result.get('ideal_rate'), 1, '%')}；實驗品質分數 {fmt(quality.get('score'))} / 100"
        f"（可用權重 {fmt(quality.get('coverage'), 0, '%')}）",
        f"- 影片長度 {fmt(result.get('duration'), 1, ' 秒')}，可判讀影格 {result.get('readable_frames', 0)} / "
        f"{result.get('total_frames', 0)}",
        f"- 評分版本 `{result.get('scoring_version', 'unknown')}`，門檻來自 `shared/thresholds.csv`："
        f"肘內角 {fmt(rules.get('elbow_min'), 0)}–{fmt(rules.get('elbow_max'), 0)}°、"
        f"水平外展至少 {fmt(rules.get('lift_min'), 0)}°",
        "",
        "合格＝理想＋可以；有疑慮與不合格不計入合格。角度由 AI 從影像估算，僅供練習參考。",
    ]
    return "\n".join(lines)


# ──────────────────────────────
# 圖表
# ──────────────────────────────

def _series(analysis: dict) -> dict:
    return {s["source_key"]: s for s in analysis.get("series", [])}


def angle_figure(analysis: dict, result: dict):
    series = _series(analysis)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6.2), sharex=True)
    for key, color in (("left_elbow", "#1f77b4"), ("right_elbow", "#ff7f0e")):
        s = series.get(key)
        if s:
            t = [p["time_s"] for p in s["samples"]]
            y = [np.nan if p["angle_deg"] is None else p["angle_deg"] for p in s["samples"]]
            ax1.plot(t, y, color=color, lw=1.2, label=JOINT_NAMES[key])
    for key, color in (("left_lift", "#2ca02c"), ("right_lift", "#d62728")):
        s = series.get(key)
        if s:
            t = [p["time_s"] for p in s["samples"]]
            y = [np.nan if p["angle_deg"] is None else p["angle_deg"] for p in s["samples"]]
            ax2.plot(t, y, color=color, lw=1.2, label=JOINT_NAMES[key])
    for rep in result.get("reps", []):
        color = "#2ca02c" if rep.get("status") == "correct" else "#d62728"
        for ax in (ax1, ax2):
            ax.axvline(rep.get("peak", 0), color=color, alpha=.35, lw=1, ls="--")
    ax1.set_ylabel("肘內角 (°)")
    ax2.set_ylabel("上臂抬舉角 (°)\n肩軸投影・計次用")
    ax2.set_xlabel("時間 (秒)　虛線＝每一下頂點（綠＝合格，紅＝未合格）")
    ax1.legend(loc="lower right", fontsize=9)
    ax2.legend(loc="upper right", fontsize=9)
    ax1.set_title("Week 6｜關節角度時間序列")
    for ax in (ax1, ax2):
        ax.grid(alpha=.3)
    fig.tight_layout()
    return fig


def velocity_figure(analysis: dict):
    series = _series(analysis)
    fig, ax = plt.subplots(figsize=(10, 3.4))
    for key, color in (("left_lift", "#2ca02c"), ("right_lift", "#d62728")):
        s = series.get(key)
        if s:
            t = [p["time_s"] for p in s["samples"]]
            v = [np.nan if p["velocity_deg_s"] is None else p["velocity_deg_s"] for p in s["samples"]]
            ax.plot(t, v, color=color, lw=1, label=JOINT_NAMES[key])
    ax.axhline(0, color="#999", lw=.8)
    ax.set_title("Week 6｜上臂角速度（去除跳點、5 幀中位數平滑後微分）")
    ax.set_xlabel("時間 (秒)")
    ax.set_ylabel("角速度 (°/s)")
    ax.legend(fontsize=9)
    ax.grid(alpha=.3)
    fig.tight_layout()
    return fig


def wavelet_figure(analysis: dict, joint: str = "left_lift"):
    s = _series(analysis).get(joint)
    fig, ax = plt.subplots(figsize=(10, 3.6))
    w = s and s.get("wavelet")
    if not w:
        ax.text(.5, .5, "資料不足，無法計算小波功率", ha="center", va="center", transform=ax.transAxes)
        ax.set_axis_off()
        return fig
    power = np.array(w["power"], dtype=float)
    top = np.nanmax(power)
    # 對數色階：週期性動作的主頻很強，線性色階會把其他頻率壓成全黑
    norm = matplotlib.colors.LogNorm(vmin=max(top*1e-3, 1e-9), vmax=top) if top > 0 else None
    mesh = ax.pcolormesh(w["time_s"], w["frequency_hz"], np.ma.masked_invalid(np.clip(power, top*1e-3, None)),
                         shading="auto", cmap="magma", norm=norm)
    fig.colorbar(mesh, ax=ax, label="功率（對數色階）")
    ax.set_title(f"Week 7｜Morlet 小波功率：{JOINT_NAMES.get(joint, joint)}（灰底＝邊界、休息或缺失）")
    ax.set_facecolor("#d9d9d9")
    ax.set_xlabel("時間 (秒)")
    ax.set_ylabel("頻率 (Hz)")
    fig.tight_layout()
    return fig


# ──────────────────────────────
# CSV
# ──────────────────────────────

def write_csvs(result: dict, analysis: dict, folder: Path) -> list[Path]:
    from backend.reports import reps_csv  # 與網站「下載逐次明細 CSV」同一份格式

    folder.mkdir(parents=True, exist_ok=True)
    reps_path = folder / "reps.csv"
    reps_path.write_bytes(reps_csv(result))

    summary_path = folder / "summary.csv"
    quality = result.get("quality_index") or {}
    with summary_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["total_reps", "scored_reps", "passed_reps", "failed_reps", "unreadable_reps",
                    "pass_rate_pct", "ideal_rate_pct", "quality_score", "quality_coverage_pct",
                    "duration_s", "readable_frames", "total_frames", "scoring_version",
                    "analysis_version"])
        w.writerow([result.get(k) for k in ("total_reps", "scored_reps", "passed_reps", "failed_reps",
                                             "unreadable_reps", "pass_rate", "ideal_rate")]
                   + [quality.get("score"), quality.get("coverage")]
                   + [result.get(k) for k in ("duration", "readable_frames", "total_frames",
                                               "scoring_version", "analysis_version")])

    joints_path = folder / "joint_angles.csv"
    stats_path = folder / "joint_statistics.csv"
    with joints_path.open("w", newline="", encoding="utf-8-sig") as f, \
            stats_path.open("w", newline="", encoding="utf-8-sig") as g:
        w, ws = csv.writer(f), csv.writer(g)
        w.writerow(["joint", "time_s", "segment_id", "angle_deg", "velocity_deg_s"])
        header_done = False
        for s in analysis.get("series", []):
            for p in s["samples"]:
                w.writerow([s["source_key"], p["time_s"], p["segment_id"], p["angle_deg"], p["velocity_deg_s"]])
            stats = s["statistics"]
            if not header_done:
                ws.writerow(["joint", "angle_definition", *stats.keys()])
                header_done = True
            ws.writerow([s["source_key"], s["angle_definition"], *stats.values()])
    return [summary_path, reps_path, joints_path, stats_path]


# ──────────────────────────────
# 命令列模式
# ──────────────────────────────

def run_cli(video: str, out: str) -> None:
    folder = Path(out)
    print(f"分析中：{video}")
    result, analysis = analyze(video)
    files = write_csvs(result, analysis, folder)
    for name, fig in (("angles.png", angle_figure(analysis, result)),
                      ("velocity.png", velocity_figure(analysis)),
                      ("wavelet_left_lift.png", wavelet_figure(analysis, "left_lift"))):
        fig.savefig(folder / name, dpi=130)
        plt.close(fig)
        files.append(folder / name)
    (folder / "result.json").write_text(
        json.dumps({"result": result, "statistics": {s["source_key"]: s["statistics"]
                                                     for s in analysis["series"]}},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    files.append(folder / "result.json")
    print(summary_markdown(result, analysis).replace("**", "").replace("### ", ""))
    print()
    for row in rep_rows(result):
        print(f"第 {row[0]} 下｜{row[2]}｜{row[3]} 分｜肘 {row[4]}/{row[5]}°｜外展 {row[6]}/{row[7]}°")
    print("\n已輸出：")
    for path in files:
        print("  ", path)


# ──────────────────────────────
# Gradio 介面
# ──────────────────────────────

def build_ui():
    import gradio as gr

    demo_video = ROOT / "demo" / "demo_reverse_fly.mp4"

    def run(video, joint):
        if not video:
            raise gr.Error("請先上傳影片。")
        try:
            result, analysis = analyze(video)
        except ValueError as error:
            raise gr.Error(str(error))
        folder = Path(tempfile.mkdtemp(prefix="reverse_fly_"))
        files = write_csvs(result, analysis, folder)
        state = {"analysis": analysis}
        return (summary_markdown(result, analysis), rep_rows(result),
                angle_figure(analysis, result), velocity_figure(analysis),
                wavelet_figure(analysis, joint), [str(p) for p in files], state)

    def redraw(state, joint):
        if not state:
            return None
        return wavelet_figure(state["analysis"], joint)

    with gr.Blocks(title="反向飛鳥 AI 教練") as ui:
        gr.Markdown(
            "# 反向飛鳥 AI 教練｜影片分析\n"
            "上傳一段**站姿俯身反向飛鳥**影片（MP4／MOV／AVI／WebM，100 MB、120 秒內）。"
            "請固定鏡頭，讓肩、肘、腕、髖入鏡，片頭先雙手下垂穩定 2 秒。"
            "分析在本機進行，不會儲存影片或結果。"
        )
        with gr.Row():
            with gr.Column(scale=1):
                video = gr.Video(label="訓練影片", sources=["upload"])
                joint = gr.Dropdown(choices=[(v, k) for k, v in JOINT_NAMES.items()],
                                    value="left_lift", label="小波分析部位")
                button = gr.Button("開始分析", variant="primary")
                if demo_video.is_file():
                    gr.Examples([[str(demo_video), "left_lift"]], inputs=[video, joint],
                                label="範例影片（點一下載入）")
            with gr.Column(scale=2):
                summary = gr.Markdown("尚未分析。")
                table = gr.Dataframe(headers=REP_HEADERS, label="逐下判定", wrap=True, interactive=False)
        angles = gr.Plot(label="關節角度")
        velocity = gr.Plot(label="角速度")
        wavelet = gr.Plot(label="小波時頻圖")
        downloads = gr.File(label="下載 CSV（摘要、逐下明細、關節角度、統計）", file_count="multiple")
        state = gr.State()

        button.click(run, [video, joint], [summary, table, angles, velocity, wavelet, downloads, state])
        joint.change(redraw, [state, joint], wavelet)
    return ui


def main():
    parser = argparse.ArgumentParser(description="反向飛鳥 AI 教練：Gradio 介面／命令列分析")
    parser.add_argument("--cli", metavar="VIDEO", help="不開網頁，直接分析這部影片並輸出 CSV 與圖表")
    parser.add_argument("--out", default="outputs", help="命令列模式的輸出資料夾（預設 outputs）")
    parser.add_argument("--port", type=int, default=7860, help="網頁介面連接埠（預設 7860）")
    args = parser.parse_args()
    if args.cli:
        run_cli(args.cli, args.out)
    else:
        build_ui().launch(server_name="127.0.0.1", server_port=args.port)


if __name__ == "__main__":
    main()
