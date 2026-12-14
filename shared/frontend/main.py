
import cv2

from vision.camera import Camera
from vision.pose_detector import PoseDetector
from vision.pose_quality import PoseQualityTracker
from vision.skeleton_drawer import draw_skeleton
from vision.calibration import MotionCalibration

from config import WINDOW_NAME, MIRROR_DISPLAY


# ==============================
# 1. 角度顯示格式
# ==============================

def format_angle(value):

    if value is None:
        return "N/A"

    return f"{value:.1f} deg"


# ==============================
# 2. 主程式
# ==============================

def main():

    camera = Camera()

    detector = PoseDetector()

    quality_tracker = PoseQualityTracker(
        stable_seconds=1.0
    )

    calibration = MotionCalibration()

    try:

        # 開啟攝影機
        camera.open()

        # 載入 MediaPipe 模型
        detector.open()
        
        # 設定攝影機視窗大小
        cv2.namedWindow(
            WINDOW_NAME,
            cv2.WINDOW_NORMAL
        )

        cv2.resizeWindow(
            WINDOW_NAME,
            1280,
            720
        )

        print(
            "請坐下、斜側面面對攝影機，"
            "雙手自然下垂"
        )

        print("R：重新校正")

        print(
            "Q、ESC 或 Control + C："
            "結束程式"
        )


        while True:


            # ======================
            # 3. 取得即時攝影機影像
            # ======================

            frame = camera.read()

            if frame is None:

                continue


            # ======================
            # 4. 人體姿態估測
            # ======================

            pose_frame = detector.detect(frame)

            t = pose_frame["timestamp"]


            # ======================
            # 5. 自動重新校正
            # ======================

            if calibration.retry_due(t):

                # 解除原本分析側
                quality_tracker.reset()

                # 清除校正資料
                calibration.reset()

                print("====================")

                print(
                    "自動重新校正："
                    "已解除原分析側"
                )

                print("====================")


            # ======================
            # 6. 拍攝品質判斷
            # ======================

            quality = quality_tracker.update(

                pose_frame,

                allow_reselect=(
                    calibration.status
                    == "WAIT_START"
                )
            )

            pose_frame["quality"] = quality


            # ======================
            # 7. 動作校正
            # ======================

            result = calibration.update(
                pose_frame
            )

            pose_frame["calibration"] = result


            # 確認是否可以開始正式訓練
            training_ready = (
                quality["usable"]
                and result["passed"]
            )


            # ======================
            # 8. 繪製人體骨架
            # ======================

            display_frame = draw_skeleton(
                frame,
                pose_frame
            )


            # 鏡像顯示
            if MIRROR_DISPLAY:

                display_frame = cv2.flip(
                    display_frame,
                    1
                )


            # ======================
            # 9. 品質提示顏色
            # ======================

            colors = {

                "READY": (0, 255, 0),

                "CALIBRATING": (0, 255, 255),

                "LOW_QUALITY": (0, 165, 255),

                "NO_PERSON": (0, 0, 255)
            }


            # 校正提示顏色
            if result["status"] == "FAILED":

                cal_color = (0, 0, 255)

            elif training_ready:

                cal_color = (0, 255, 0)

            else:

                cal_color = (0, 255, 255)


            message = result["message"]


            # 校正成功但目前品質不足
            if (
                result["passed"]
                and not quality["usable"]
            ):

                message = (
                    "Training blocked - adjust camera"
                )


            white = (255, 255, 255)


            # ======================
            # 10. 整理畫面顯示資訊
            # ======================

            items = [

                (
                    quality["message"],

                    colors[quality["status"]]
                ),

                (
                    f"Landmarks: "
                    f"{len(pose_frame['landmarks'])}",

                    white
                ),

                (
                    f"Tracking side: "
                    f"{quality['locked_side']}",

                    white
                ),

                (
                    message,

                    cal_color
                ),

                (
                    f"Arm angle: "
                    f"{format_angle(result['arm_raise_angle'])}",

                    white
                ),

                (
                    f"Torso angle: "
                    f"{format_angle(result['torso_angle'])}",

                    white
                ),

                (
                    f"Upper arm vs down: "
                    f"{format_angle(result['arm_down_angle'])}",

                    white
                ),

                (
                    f"Trial change: "
                    f"{format_angle(result['raise_range'])}",

                    white
                ),

                (
                    "R: Recalibrate | Q: Exit",

                    white
                )
            ]


            # ======================
            # 11. 顯示文字資訊
            # ======================

            
            for i, (text, color) in enumerate(items):

                # 放大文字
                font_scale = 1.2
                thickness = 3

                # 校正操作指令特別放大
                if i == 3:
                    font_scale = 1.6
                    thickness = 4

                x = 20
                y = 45 + i * 50

                # 計算文字大小
                (text_width, text_height), baseline = cv2.getTextSize(
                    text,
                    cv2.FONT_HERSHEY_SIMPLEX,
                    font_scale,
                    thickness
                )

                # 加入黑色背景
                cv2.rectangle(
                    display_frame,
                    (x - 8, y - text_height - 8),
                    (x + text_width + 8, y + baseline + 5),
                    (0, 0, 0),
                    -1
                )

                # 顯示文字
                cv2.putText(
                    display_frame,
                    text,
                    (x, y),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    font_scale,
                    color,
                    thickness,
                    cv2.LINE_AA
                )



            # ======================
            # 12. Terminal 測試資訊
            # ======================

            if pose_frame["frame_id"] % 30 == 0:

                print("--------------------")

                print(
                    "影格編號：",
                    pose_frame["frame_id"]
                )

                print(
                    "關鍵點數量：",
                    len(
                        pose_frame["landmarks"]
                    )
                )

                print(
                    "三維關鍵點數量：",
                    len(
                        pose_frame["world_landmarks"]
                    )
                )

                print(
                    "拍攝品質：",
                    quality["status"]
                )

                print(
                    "可判讀：",
                    quality["usable"]
                )

                print(
                    "有效分析側：",
                    quality["valid_sides"]
                )

                print(
                    "目前分析側：",
                    quality["locked_side"]
                )

                print(
                    "校正狀態：",
                    result["status"]
                )

                print(
                    "校正訊息：",
                    message
                )

                print(
                    "校正失敗原因：",
                    result["failure_reason"]
                )

                print(
                    "手臂抬舉角度：",

                    format_angle(
                        result["arm_raise_angle"]
                    )
                )

                print(
                    "軀幹角度：",

                    format_angle(
                        result["torso_angle"]
                    )
                )

                print(
                    "上臂與向下方向夾角：",

                    format_angle(
                        result["arm_down_angle"]
                    )
                )

                print(
                    "試做角度變化：",

                    format_angle(
                        result["raise_range"]
                    )
                )

                print(
                    "起始角度：",

                    format_angle(
                        result["baseline_angle"]
                    )
                )

                print(
                    "最高角度：",

                    format_angle(
                        result["peak_angle"]
                    )
                )

                ratio = result["valid_ratio"]

                if ratio is not None:

                    print(
                        f"有效影格比例："
                        f"{ratio:.1%}"
                    )

                else:

                    print(
                        "有效影格比例：N/A"
                    )

                print(
                    "可以開始訓練：",
                    training_ready
                )

                print("--------------------")


            # ======================
            # 13. 顯示攝影機畫面
            # ======================

            cv2.imshow(
                WINDOW_NAME,
                display_frame
            )


            # ======================
            # 14. 鍵盤控制
            # ======================

            key = cv2.waitKey(10) & 0xFF


            # 手動重新校正
            if key in (
                ord("r"),
                ord("R")
            ):

                quality_tracker.reset()

                calibration.reset()

                print(
                    "手動重新校正："
                    "已解除原分析側"
                )


            # 結束程式
            if key in (
                ord("q"),
                ord("Q"),
                27
            ):

                break


    # ==========================
    # 15. 手動停止程式
    # ==========================

    except KeyboardInterrupt:

        print(
            "\n使用者手動停止程式"
        )


    # ==========================
    # 16. 釋放資源
    # ==========================

    finally:

        try:

            detector.close()

        finally:

            camera.release()

            cv2.destroyAllWindows()

        print("程式已結束")


if __name__ == "__main__":

    main()
