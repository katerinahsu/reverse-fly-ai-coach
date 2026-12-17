"""Analyze a video containing one set of bilateral reverse flys."""

import argparse
import math
from pathlib import Path

from analysis.reverse_fly import ReverseFlyAnalyzer, measure_pose


def analyze_video(video_path, model_path, analyzer):
    import cv2
    import mediapipe as mp

    vision = mp.tasks.vision
    options = vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=Path(model_path).read_bytes()),
        running_mode=vision.RunningMode.VIDEO,
    )
    capture = cv2.VideoCapture(str(video_path))
    frame_count = 0
    readable_frames = 0
    previous_ms = -1

    try:
        if not capture.isOpened():
            raise ValueError(f"無法開啟影片：{video_path}")
        fps = capture.get(cv2.CAP_PROP_FPS)
        frame_ms = 1000 / fps if math.isfinite(fps) and fps > 0 else 1000 / 30

        with vision.PoseLandmarker.create_from_options(options) as landmarker:
            while True:
                ok, frame = capture.read()
                if not ok:
                    break
                position_ms = capture.get(cv2.CAP_PROP_POS_MSEC)
                if not math.isfinite(position_ms) or round(position_ms) <= previous_ms:
                    position_ms = max(frame_count * frame_ms, previous_ms + 1)
                timestamp_ms = round(position_ms)
                previous_ms = timestamp_ms
                frame_count += 1

                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                result = landmarker.detect_for_video(image, timestamp_ms)
                pose = (
                    measure_pose(result.pose_world_landmarks[0])
                    if result.pose_world_landmarks else None
                )
                if pose is not None:
                    readable_frames += 1
                analyzer.update(timestamp_ms, pose)
    finally:
        capture.release()

    if frame_count == 0:
        raise ValueError("影片中沒有可解碼的影格")
    return readable_frames, frame_count


def print_report(analyzer, readable_frames, frame_count):
    labels = {"correct": "合格", "incorrect": "未達標", "unreadable": "無法評估"}
    print(f"可量測雙側上臂的影格 {readable_frames}/{frame_count}")
    for number, rep in enumerate(analyzer.reps, start=1):
        lift_left, lift_right = (f"{angle:.1f}°" for angle in rep.lift)
        elbow_left, elbow_right = (
            f"{angle:.1f}°" if angle is not None else "無法讀取" for angle in rep.elbow
        )
        print(
            f"第 {number} 下  {rep.start_ms / 1000:.2f}–{rep.end_ms / 1000:.2f} 秒  "
            f"{labels[rep.status]}｜幅度 左 {lift_left} / 右 {lift_right}｜"
            f"頂點手肘 左 {elbow_left} / 右 {elbow_right}"
        )
        if rep.messages:
            print("  " + "、".join(rep.messages))

    print()
    print("整組摘要")
    print(f"完成 {len(analyzer.reps)} 下")
    for status, label in labels.items():
        print(f"{label} {sum(rep.status == status for rep in analyzer.reps)} 下")
    rate = analyzer.pass_rate
    if rate is None:
        print("整組合格率：無可評估次數")
    else:
        print(f"整組合格率：{rate:.1%}（合格 ÷ 可評估次數）")


def main():
    parser = argparse.ArgumentParser(description="用影片逐下分析雙手反向飛鳥")
    parser.add_argument("video", type=Path, help="一組動作的影片路徑")
    parser.add_argument(
        "--model", type=Path,
        default=Path(__file__).resolve().parent / "opencv_mediapipe/assets/models/pose_landmarker_lite.task",
        help="MediaPipe Pose Landmarker 的 .task 檔案",
    )
    parser.add_argument(
        "--target-lift", type=float, default=None,
        help="每側上臂開合幅度的合格門檻，預設讀取 thresholds.csv",
    )
    parser.add_argument("--report", type=Path, help="另存含 Week 6 與 Week 7 的 JSON 報告")
    args = parser.parse_args()
    if args.target_lift is not None and not 25 <= args.target_lift <= 90:
        parser.error("--target-lift 必須介於 25 和 90 度")
    if not args.video.is_file():
        parser.error(f"找不到影片：{args.video}")
    if not args.model.is_file():
        parser.error(f"找不到模型：{args.model}。請依 README 下載，或用 --model 指定。")

    # The integrated CLI uses the same measurement stream as the web app.
    import json
    import sys
    root = Path(__file__).resolve().parent
    shared = root / "shared"
    if not shared.is_dir():
        shared = root.parent / "shared"
    sys.path.insert(0, str(shared))
    from backend import training
    from backend.features import features
    from opencv_mediapipe import vision

    vision.MODEL_PATH = args.model
    try:
        result = training.recording(args.video, target_lift=args.target_lift or training.TARGET_LIFT)
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"分析失敗：{error}\n")
    for r in result['reps']:
        print(f"第 {r['rep']} 下・{r['peak']:.2f} 秒", r["grade"], r["rep_score"], "分",
              "左右手肘", r['left']['elbow'], r['right']['elbow'],
              "左右幅度", r['left']['lift'], r['right']['lift'], *r['notes'])
    print("整組合格率", "無可評估次數" if result['pass_rate'] is None else f"{result['pass_rate']}%")
    print("理想率",result["ideal_rate"])
    if args.report:
        result['analysis'] = features(result.pop('samples'))
        with args.report.open('x', encoding='utf-8') as output:
            json.dump(result, output, ensure_ascii=False, allow_nan=False)


if __name__ == "__main__":
    main()
