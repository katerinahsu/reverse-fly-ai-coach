
from pathlib import Path

# ==============================
# 專案路徑設定
# ==============================

BASE_DIR = Path(__file__).resolve().parent

MODEL_PATH = (
    BASE_DIR / "assets" / "models"
    / "pose_landmarker_lite.task"
)

# ==============================
# 攝影機設定
# ==============================

CAMERA_ID = 0

CAMERA_WARMUP_SECONDS = 2

MAX_FAILED_READS = 30

MIRROR_DISPLAY = True

# ==============================
# MediaPipe 模型設定
# ==============================

NUM_POSES = 1

MIN_DETECTION_CONFIDENCE = 0.5

MIN_PRESENCE_CONFIDENCE = 0.5

MIN_TRACKING_CONFIDENCE = 0.5

MIN_VISIBILITY = 0.7

# ==============================
# 視窗設定
# ==============================

WINDOW_NAME = "Reverse Fly AI Coach"

# ==============================
# 人體關鍵點設定
# ==============================

REQUIRED_JOINTS = {
    "left": [11, 13, 15, 23],
    "right": [12, 14, 16, 24]
}

# ==============================
# 人體骨架連線
# ==============================

CONNECTIONS = [
    (11, 12),
    (11, 13),
    (13, 15),
    (12, 14),
    (14, 16),
    (11, 23),
    (12, 24),
    (23, 24),
    (23, 25),
    (24, 26),
    (25, 27),
    (26, 28)
]
