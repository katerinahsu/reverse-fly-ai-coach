
import cv2
import time
import platform

from config import (
    CAMERA_ID,
    CAMERA_WARMUP_SECONDS,
    MAX_FAILED_READS
)


class Camera:

    def __init__(self, camera_id=CAMERA_ID):

        self.camera_id = camera_id
        self.cap = None
        self.failed_count = 0

    # ==============================
    # 選擇攝影機後端
    # ==============================

    def get_backend(self):

        system = platform.system()

        if system == "Darwin":
            return cv2.CAP_AVFOUNDATION

        elif system == "Windows":
            return cv2.CAP_DSHOW

        elif system == "Linux":
            return cv2.CAP_V4L2

        else:
            return cv2.CAP_ANY

    # ==============================
    # 開啟攝影機
    # ==============================

    def open(self):

        if self.cap is not None:
            self.release()

        backend = self.get_backend()

        self.cap = cv2.VideoCapture(
            self.camera_id,
            backend
        )

        if not self.cap.isOpened():

            self.release()

            raise RuntimeError("無法開啟攝影機")

        self.failed_count = 0

        print("目前作業系統：", platform.system())
        print("攝影機成功開啟！")

        time.sleep(CAMERA_WARMUP_SECONDS)

    # ==============================
    # 讀取攝影機影像
    # ==============================

    def read(self):

        if self.cap is None:
            raise RuntimeError("攝影機尚未開啟")

        ok, frame = self.cap.read()

        if not ok or frame is None:

            self.failed_count += 1

            if self.failed_count >= MAX_FAILED_READS:

                raise RuntimeError(
                    "連續讀取攝影機影像失敗"
                )

            time.sleep(0.1)

            return None

        self.failed_count = 0

        return frame

    # ==============================
    # 關閉攝影機
    # ==============================

    def release(self):

        if self.cap is not None:

            self.cap.release()

            self.cap = None

            print("攝影機已關閉")
