
import cv2

from config import CONNECTIONS
from vision.pose_quality import is_valid_point


# ==============================
# 繪製人體骨架
# ==============================

def draw_skeleton(frame, pose_frame):

    # 複製影像，避免修改原始畫面
    display_frame = frame.copy()

    if not pose_frame["detected"]:
        return display_frame

    height, width = display_frame.shape[:2]

    points = pose_frame["landmarks"]


    # ==========================
    # 1. 繪製綠色骨架連線
    # ==========================

    for a, b in CONNECTIONS:

        point_a = points.get(a)
        point_b = points.get(b)

        # 過濾無效關鍵點
        if not (
            is_valid_point(point_a)
            and is_valid_point(point_b)
        ):
            continue

        x1 = int(point_a["x"] * (width - 1))
        y1 = int(point_a["y"] * (height - 1))

        x2 = int(point_b["x"] * (width - 1))
        y2 = int(point_b["y"] * (height - 1))

        cv2.line(
            display_frame,
            (x1, y1),
            (x2, y2),
            (0, 255, 0),
            2
        )


    # ==========================
    # 2. 繪製紅色人體關鍵點
    # ==========================

    for point in points.values():

        if not is_valid_point(point):
            continue

        x = int(point["x"] * (width - 1))
        y = int(point["y"] * (height - 1))

        cv2.circle(
            display_frame,
            (x, y),
            4,
            (0, 0, 255),
            -1
        )

    return display_frame
