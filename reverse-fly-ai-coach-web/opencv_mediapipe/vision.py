"""Read video and images with OpenCV and detect MediaPipe landmarks."""

from pathlib import Path
import math
import time
import os

import cv2
import mediapipe as mp
import numpy as np

from opencv_mediapipe.tracking import is_valid_point


MODEL_PATH = (
    Path(__file__).resolve().parent / "assets" / "models" / "pose_landmarker_lite.task"
)


NUM_POSES = 1


MIN_DETECTION_CONFIDENCE = 0.5


MIN_PRESENCE_CONFIDENCE = 0.5


MIN_TRACKING_CONFIDENCE = 0.5


CONNECTIONS = (
    (11, 12),
    (11, 13),
    (13, 15),
    (12, 14),
    (14, 16),
    (11, 23),
    (12, 24),
    (23, 24),
    (23, 25),
    (25, 27),
    (24, 26),
    (26, 28),
)


class PoseDetector:
    # 1. 初始化設定

    def __init__(self):

        self.landmarker = None

        self.start_time = None

        self.last_timestamp = -1

        self.frame_id = 0

    # 2. 載入 MediaPipe 模型

    def open(self):

        if self.landmarker is not None:
            self.close()

        if not MODEL_PATH.is_file():
            raise FileNotFoundError(f"找不到模型：{MODEL_PATH}")

        options = mp.tasks.vision.PoseLandmarkerOptions(
            # 以位元組載入，避免 Windows 上 MediaPipe 無法開啟含中文等非 ASCII 字元的路徑
            base_options=mp.tasks.BaseOptions(model_asset_buffer=MODEL_PATH.read_bytes()),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_poses=NUM_POSES,
            min_pose_detection_confidence=(MIN_DETECTION_CONFIDENCE),
            min_pose_presence_confidence=(MIN_PRESENCE_CONFIDENCE),
            min_tracking_confidence=(MIN_TRACKING_CONFIDENCE),
        )

        self.landmarker = mp.tasks.vision.PoseLandmarker.create_from_options(options)

        self.start_time = time.monotonic()

        self.last_timestamp = -1

        self.frame_id = 0

        print("MediaPipe 模型載入成功！")

    # 3. 擷取人體關鍵點

    def extract_landmarks(self, landmarks):

        points = {}

        for index, point in enumerate(landmarks):
            points[index] = {
                "x": float(point.x),
                "y": float(point.y),
                "z": float(point.z),
                "visibility": (
                    float(point.visibility) if point.visibility is not None else 0.0
                ),
            }

        return points

    # 4. 即時人體姿態估測

    def detect(self, frame, *, timestamp_ms=None):

        if self.landmarker is None:
            raise RuntimeError("MediaPipe 模型尚未載入")

        height, width = frame.shape[:2]

        # 計算影格時間戳
        if timestamp_ms is None:
            timestamp_ms = int((time.monotonic() - self.start_time) * 1000)

        timestamp_ms = max(timestamp_ms, self.last_timestamp + 1)

        self.last_timestamp = timestamp_ms

        # BGR 轉換成 RGB
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)

        # 人體姿態估測
        result = self.landmarker.detect_for_video(mp_image, timestamp_ms)

        detected = bool(result.pose_landmarks)

        points = {}
        world_points = {}

        # 擷取 33 個人體關鍵點
        if detected:
            points = self.extract_landmarks(result.pose_landmarks[0])

            if result.pose_world_landmarks:
                world_points = self.extract_landmarks(result.pose_world_landmarks[0])

        # 建立共用資料格式
        pose_frame = {
            "frame_id": self.frame_id,
            "timestamp": timestamp_ms / 1000,
            "image_width": width,
            "image_height": height,
            "detected": detected,
            "landmarks": points,
            "world_landmarks": world_points,
        }

        self.frame_id += 1

        return pose_frame

    # 5. 關閉 MediaPipe 模型

    def close(self):

        if self.landmarker is not None:
            self.landmarker.close()

            self.landmarker = None

            print("MediaPipe 模型已關閉")


def decode_image(image_bytes):
    return cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)


def encode_jpeg(frame):
    success, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return buffer.tobytes() if success else None


class InvalidVideo(ValueError):
    """The input is not a readable recording of the requested length."""


def iter_pose_frames(path, *, max_duration_ms):
    capture = cv2.VideoCapture(str(path))
    detector = PoseDetector()
    frame_index = 0
    previous_ms = -1
    is_render = os.getenv("RENDER") == "true"

    try:
        if not capture.isOpened():
            raise InvalidVideo(
                "無法開啟影片。請確認檔案能正常播放。"
            )

        fps = capture.get(cv2.CAP_PROP_FPS)

        if is_render:
            width = capture.get(cv2.CAP_PROP_FRAME_WIDTH)
            height = capture.get(cv2.CAP_PROP_FRAME_HEIGHT)

            if (
                not all(
                    math.isfinite(v) and 0 < v <= 1920
                    for v in (width, height)
                )
                or width * height > 2073600
            ):
                raise InvalidVideo(
                    "展示版僅支援 1080p 以下影片，請降低解析度後再上傳。"
                )

            if not math.isfinite(fps) or not (0 < fps <= 60):
                raise InvalidVideo(
                    "展示版僅支援有效影格率且不超過 60 FPS 的影片。"
                )

        frame_ms = (
            1000 / fps
            if math.isfinite(fps) and fps > 0
            else 1000 / 30
        )

        ok, frame = capture.read()

        if not ok:
            raise InvalidVideo("影片中沒有可讀取的影格。")

        detector.open()

        while ok:
            if is_render:
                height, width = frame.shape[:2]

                if (
                    width > 1920
                    or height > 1920
                    or width * height > 2073600
                ):
                    raise InvalidVideo(
                        "影片影格解析度超過展示版限制。"
                    )

                if frame_index >= 1800:
                    raise InvalidVideo(
                        "影片影格數過多，請縮短影片後再上傳。"
                    )

            position = capture.get(cv2.CAP_PROP_POS_MSEC)

            if (
                not math.isfinite(position)
                or round(position) <= previous_ms
            ):
                position = max(
                    frame_index * frame_ms,
                    previous_ms + 1
                )

            timestamp_ms = round(position)

            if timestamp_ms > max_duration_ms:
                raise InvalidVideo(
                    f"影片超過 {max_duration_ms // 1000} 秒，請剪成單組動作後再上傳。"
                )

            yield detector.detect(
                frame,
                timestamp_ms=timestamp_ms
            )

            frame_index += 1
            previous_ms = timestamp_ms
            ok, frame = capture.read()

    except cv2.error as error:
        raise InvalidVideo(
            "無法解碼影片。請換一個檔案或轉成 MP4 後重試。"
        ) from error

    finally:
        capture.release()
        detector.close()


def draw_skeleton(frame, pose_frame):

    # 複製影像，避免修改原始畫面
    display_frame = frame.copy()

    if not pose_frame["detected"]:
        return display_frame

    height, width = display_frame.shape[:2]

    points = pose_frame["landmarks"]

    # 1. 繪製綠色骨架連線

    for a, b in CONNECTIONS:
        point_a = points.get(a)
        point_b = points.get(b)

        # 過濾無效關鍵點
        if not (is_valid_point(point_a) and is_valid_point(point_b)):
            continue

        x1 = int(point_a["x"] * (width - 1))
        y1 = int(point_a["y"] * (height - 1))

        x2 = int(point_b["x"] * (width - 1))
        y2 = int(point_b["y"] * (height - 1))

        cv2.line(display_frame, (x1, y1), (x2, y2), (0, 255, 0), 2)

    # 2. 繪製紅色人體關鍵點

    for point in points.values():
        if not is_valid_point(point):
            continue

        x = int(point["x"] * (width - 1))
        y = int(point["y"] * (height - 1))

        cv2.circle(display_frame, (x, y), 4, (0, 0, 255), -1)

    return display_frame
