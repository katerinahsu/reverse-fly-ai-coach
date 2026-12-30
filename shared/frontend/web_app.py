
import base64
import atexit
import uuid
import math
from copy import copy

import cv2
import numpy as np

from backend.training import measure
from flask import Flask, render_template, request, jsonify

from vision.pose_detector import PoseDetector
from vision.browser_pose import BrowserPoseDetector
from vision.pose_quality import PoseQualityTracker
from vision.skeleton_drawer import draw_skeleton
from vision.calibration import MotionCalibration, get_angles


# ==============================
# 1. 初始化 Flask
# ==============================

app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024

detector = None
quality_tracker = None
calibration = None
session_id = None


# ==============================
# 2. 釋放資源
# ==============================

def close_detector():

    global detector
    global quality_tracker
    global calibration
    global session_id

    old_detector = detector

    detector = None
    quality_tracker = None
    calibration = None
    session_id = None

    if old_detector is not None:

        old_detector.close()


atexit.register(close_detector)


def valid_session():

    return (

        detector is not None

        and session_id is not None

        and request.headers.get(
            "X-Session-ID"
        ) == session_id

    )


# ==============================
# 3. 計算三維手肘角度
# ==============================

def get_elbow_angle(pose_frame, quality):

    side = quality.get("locked_side")


    # 確認分析側及影像品質

    if (

        not quality.get("usable")

        or side not in ("left", "right")

    ):

        return None


    # 左右側的肩膀、手肘及手腕

    if side == "left":

        indices = (11, 13, 15)

    else:

        indices = (12, 14, 16)


    image_points = pose_frame.get(
        "landmarks", {}
    )

    world_points = pose_frame.get(
        "world_landmarks", {}
    )


    coords = []


    for index in indices:

        image = image_points.get(index)

        point = world_points.get(index)


        if image is None or point is None:

            return None


        # 確認可見度及是否位於畫面中

        if not (

            image.get("visibility", 0) >= 0.7

            and 0 <= image["x"] <= 1

            and 0 <= image["y"] <= 1

        ):

            return None


        xyz = tuple(

            float(point[k])

            for k in ("x", "y", "z")

        )


        if not all(

            math.isfinite(v)

            for v in xyz

        ):

            return None


        coords.append(xyz)


    shoulder, elbow, wrist = coords


    # 手肘指向肩膀

    a = tuple(

        shoulder[i] - elbow[i]

        for i in range(3)

    )


    # 手肘指向手腕

    b = tuple(

        wrist[i] - elbow[i]

        for i in range(3)

    )


    # 兩個向量的長度

    length = math.hypot(*a) * math.hypot(*b)


    if length <= 1e-12:

        return None


    # 計算兩個向量的夾角

    cosine = sum(

        x * y

        for x, y in zip(a, b)

    ) / length


    cosine = max(

        -1.0,

        min(1.0, cosine)

    )


    return math.degrees(

        math.acos(cosine)

    )


# ==============================
# 4. 首頁
# ==============================

@app.route("/")
def home():

    return render_template("index.html")


# ==============================
# 5. 啟動人體辨識
# ==============================

@app.route("/api/start", methods=["POST"])
def start_detection():

    global detector
    global quality_tracker
    global calibration
    global session_id


    try:

        close_detector()


        options = request.get_json(silent=True) if request.is_json else None
        browser_mode = isinstance(options, dict) and options.get("mode") == "browser"
        detector = BrowserPoseDetector() if browser_mode else PoseDetector()

        detector.open()


        quality_tracker = PoseQualityTracker(

            stable_seconds=1.0

        )


        # 等待開始校正

        calibration = None


        session_id = uuid.uuid4().hex


        print("網頁人體辨識已啟動")


        return jsonify({

            "success": True,

            "session_id": session_id

        })


    except Exception as error:

        app.logger.exception("模型啟動失敗")

        close_detector()


        return jsonify({

            "success": False,

            "message": str(error)

        }), 500


# ==============================
# 6. 開始或重新校正
# ==============================

@app.route("/api/calibrate", methods=["POST"])
def start_calibration():

    global calibration


    if not valid_session():

        return jsonify({

            "success": False,

            "message": "請先開啟攝影機"

        }), 409


    # 解除原本固定分析側

    quality_tracker.reset()


    # 建立新的校正流程

    calibration = MotionCalibration()


    print("使用者開始動作校正")


    return jsonify({

        "success": True

    })


# ==============================
# 7. 接收瀏覽器影像
# ==============================

@app.route("/api/analyze", methods=["POST"])
def analyze():


    if not valid_session():

        return jsonify({

            "success": False,

            "message": "辨識尚未啟動"

        }), 409


    try:


        browser_mode = isinstance(detector, BrowserPoseDetector)
        if browser_mode:
            if not request.is_json or len(request.get_data()) > 512 * 1024:
                return jsonify(success=False, message="Invalid pose sample"), 400
            payload = request.get_json(silent=True)
            if isinstance(payload, dict) and set(payload) == {"frames"}:
                samples = payload["frames"]
                if not isinstance(samples, list) or not 1 <= len(samples) <= 32:
                    return jsonify(success=False, message="Invalid pose batch"), 400
                # Validate the whole batch before changing the detector sequence.
                candidate = copy(detector)
                try:
                    batch = [candidate.detect(sample) for sample in samples]
                except ValueError:
                    return jsonify(success=False, message="Invalid pose batch"), 400
                frames = [{"frame_id": sample["frame_id"],
                           "timestamp": sample["timestamp"],
                           "measurement": measure(sample),
                           "detected": sample["detected"]} for sample in batch]
                detector.last_frame_id = candidate.last_frame_id
                detector.last_timestamp_ms = candidate.last_timestamp_ms
                return jsonify(success=True, frames=frames)
            if len(request.get_data()) > 32 * 1024:
                return jsonify(success=False, message="Invalid pose sample"), 400
            try:
                pose_frame = detector.detect(payload)
            except ValueError:
                return jsonify(success=False, message="Invalid pose sample"), 400
        else:
            image_bytes = request.get_data()


            if not image_bytes:

                return jsonify({

                    "success": False,

                    "message": "沒有收到影像"

                }), 400


            image_array = np.frombuffer(

                image_bytes,

                dtype=np.uint8

            )


            frame = cv2.imdecode(

                image_array,

                cv2.IMREAD_COLOR

            )


            if frame is None:

                return jsonify({

                    "success": False,

                    "message": "無法解碼影像"

                }), 400


            # ======================
            # 8. 人體姿態估測
            # ======================

            pose_frame = detector.detect(frame)

        timestamp = pose_frame["timestamp"]


        # ======================
        # 9. 自動重新校正
        # ======================

        if calibration is not None:

            if calibration.retry_due(timestamp):

                quality_tracker.reset()

                calibration.reset()

                print("自動重新開始校正")


        # ======================
        # 10. 拍攝品質及分析側
        # ======================

        allow_reselect = (

            calibration is None

            or calibration.status == "WAIT_START"

        )


        quality = quality_tracker.update(

            pose_frame,

            allow_reselect=allow_reselect

        )


        pose_frame["quality"] = quality


        # ======================
        # 11. 動作校正
        # ======================

        if calibration is None:


            arm_angle, torso_angle = get_angles(

                pose_frame

            )


            calibration_result = {

                "status": "WAIT_USER",

                "passed": False,

                "message": "Waiting for calibration",

                "arm_raise_angle": arm_angle,

                "torso_angle": torso_angle,

                "raise_range": None,

                "baseline_angle": None,

                "peak_angle": None,

                "valid_ratio": None,

                "failure_reason": None

            }


        else:

            calibration_result = calibration.update(

                pose_frame

            )


        pose_frame["calibration"] = (

            calibration_result

        )


        # 確認是否可以進行訓練分析

        training_ready = (

            quality["usable"]

            and calibration_result["passed"]

            and calibration_result[
                "arm_raise_angle"
            ] is not None

        )


        # ======================
        # 12. 計算手肘角度
        # ======================

        elbow_angle = get_elbow_angle(

            pose_frame,

            quality

        )


        # ======================
        # 13. 繪製人體骨架
        # ======================

        encoded_image = None
        if not browser_mode:
            display_frame = draw_skeleton(

                frame,

                pose_frame

            )


            if display_frame is None:

                display_frame = frame


            # ======================
            # 14. 編碼影像
            # ======================

            success, buffer = cv2.imencode(

                ".jpg",

                display_frame,

                [cv2.IMWRITE_JPEG_QUALITY, 80]

            )


            if not success:

                return jsonify({

                    "success": False,

                    "message": "影像編碼失敗"

                }), 500


            encoded_image = base64.b64encode(

                buffer.tobytes()

            ).decode("utf-8")


        # ======================
        # 15. 回傳辨識結果
        # ======================

        return jsonify({


            "success": True,


            "image": encoded_image,


            "detected": pose_frame["detected"],

            # 影格編號，供後端確認影格順序
            "frame_id": pose_frame["frame_id"],

            # 完整的 33 個人體關鍵點
            "landmarks": [
                {
                    "x": pose_frame["landmarks"][i]["x"],
                    "y": pose_frame["landmarks"][i]["y"],
                    "z": pose_frame["landmarks"][i]["z"],
                    "visibility": pose_frame["landmarks"][i]["visibility"]
                }
                for i in range(33)
            ] if all(
                i in pose_frame["landmarks"]
                for i in range(33)
            ) else [],


            "landmark_count": len(

                pose_frame["landmarks"]

            ),


            "quality_status": quality["status"],


            "usable": quality["usable"],


            "selected_side": quality["locked_side"],


            "valid_sides": quality["valid_sides"],


            # 手臂抬舉角度

            "arm_angle": calibration_result[

                "arm_raise_angle"

            ],


            # 軀幹角度

            "torso_angle": calibration_result[

                "torso_angle"

            ],


            # 新增：手肘角度

            "elbow_angle": elbow_angle,


            # 新增：影格分析時間戳

            "timestamp": timestamp,
            "measurement": measure(pose_frame),


            # 校正結果

            "calibration": calibration_result,


            "training_ready": training_ready,


            "message": quality["message"]


        })


    except Exception as error:

        app.logger.exception("人體辨識失敗")


        return jsonify({

            "success": False,

            "message": str(error)

        }), 500


# ==============================
# 16. 停止人體辨識
# ==============================

@app.route("/api/stop", methods=["POST"])
def stop_detection():


    if valid_session():

        close_detector()

        print("網頁人體辨識已停止")


    return jsonify({

        "success": True

    })


# ==============================
# 17. 啟動 Flask
# ==============================

if __name__ == "__main__":

    app.run(

        host="127.0.0.1",

        port=8000,

        debug=False,

        threaded=False

    )
