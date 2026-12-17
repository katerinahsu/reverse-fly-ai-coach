from pathlib import Path

import cv2
import mediapipe as mp
import time

from config import (
    MODEL_PATH,
    NUM_POSES,
    MIN_DETECTION_CONFIDENCE,
    MIN_PRESENCE_CONFIDENCE,
    MIN_TRACKING_CONFIDENCE
)


class PoseDetector:

    # ==============================
    # 1. 初始化設定
    # ==============================

    def __init__(self):

        self.landmarker = None

        self.start_time = None

        self.last_timestamp = -1

        self.frame_id = 0


    # ==============================
    # 2. 載入 MediaPipe 模型
    # ==============================

    def open(self):

        if self.landmarker is not None:
            self.close()

        if not MODEL_PATH.is_file():

            raise FileNotFoundError(
                f"找不到模型：{MODEL_PATH}"
            )

        options = mp.tasks.vision.PoseLandmarkerOptions(

            # 以位元組載入，避免 Windows 上 MediaPipe 無法開啟含非 ASCII 字元的路徑
            base_options=mp.tasks.BaseOptions(
                model_asset_buffer=Path(MODEL_PATH).read_bytes()
            ),

            running_mode=mp.tasks.vision.RunningMode.VIDEO,

            num_poses=NUM_POSES,

            min_pose_detection_confidence=(
                MIN_DETECTION_CONFIDENCE
            ),

            min_pose_presence_confidence=(
                MIN_PRESENCE_CONFIDENCE
            ),

            min_tracking_confidence=(
                MIN_TRACKING_CONFIDENCE
            )
        )

        self.landmarker = (
            mp.tasks.vision.PoseLandmarker
            .create_from_options(options)
        )

        self.start_time = time.monotonic()

        self.last_timestamp = -1

        self.frame_id = 0

        print("MediaPipe 模型載入成功！")


    # ==============================
    # 3. 擷取人體關鍵點
    # ==============================

    def extract_landmarks(self, landmarks):

        points = {}

        for index, point in enumerate(landmarks):

            points[index] = {
                "x": float(point.x),
                "y": float(point.y),
                "z": float(point.z),
                "visibility": (
                    float(point.visibility)
                    if point.visibility is not None
                    else 0.0
                )
            }

        return points


    # ==============================
    # 4. 即時人體姿態估測
    # ==============================

    def detect(self, frame):

        if self.landmarker is None:

            raise RuntimeError(
                "MediaPipe 模型尚未載入"
            )

        height, width = frame.shape[:2]

        # 計算影格時間戳
        timestamp_ms = int(
            (time.monotonic() - self.start_time)
            * 1000
        )

        timestamp_ms = max(
            timestamp_ms,
            self.last_timestamp + 1
        )

        self.last_timestamp = timestamp_ms

        # BGR 轉換成 RGB
        frame_rgb = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        mp_image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=frame_rgb
        )

        # 人體姿態估測
        result = self.landmarker.detect_for_video(
            mp_image,
            timestamp_ms
        )

        detected = bool(result.pose_landmarks)

        points = {}
        world_points = {}

        # 擷取 33 個人體關鍵點
        if detected:

            points = self.extract_landmarks(
                result.pose_landmarks[0]
            )

            if result.pose_world_landmarks:

                world_points = self.extract_landmarks(
                    result.pose_world_landmarks[0]
                )

        # 建立共用資料格式
        pose_frame = {
            "frame_id": self.frame_id,
            "timestamp": timestamp_ms / 1000,
            "image_width": width,
            "image_height": height,
            "detected": detected,
            "landmarks": points,
            "world_landmarks": world_points
        }

        self.frame_id += 1

        return pose_frame


    # ==============================
    # 5. 關閉 MediaPipe 模型
    # ==============================

    def close(self):

        if self.landmarker is not None:

            self.landmarker.close()

            self.landmarker = None

            print("MediaPipe 模型已關閉")
