
import math
from types import SimpleNamespace


def convert_landmarks(landmarks_data):
    """
    將網頁傳來的 MediaPipe JSON 資料
    轉換成 Python 動作分析程式可使用的物件。
    """

    if not isinstance(landmarks_data, list):
        raise ValueError("landmarks 必須是清單")

    if len(landmarks_data) != 33:
        raise ValueError("MediaPipe 必須提供 33 個關鍵點")

    converted = []

    for index, point in enumerate(landmarks_data):

        if not isinstance(point, dict):
            raise ValueError(
                f"第 {index} 個關鍵點格式錯誤"
            )

        try:
            x = float(point["x"])
            y = float(point["y"])
            visibility = float(
                point.get("visibility", 1.0)
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(
                f"第 {index} 個關鍵點缺少有效數值"
            ) from exc

        if not all(
            math.isfinite(value)
            for value in (x, y, visibility)
        ):
            raise ValueError(
                f"第 {index} 個關鍵點包含無效數值"
            )

        if not 0.0 <= visibility <= 1.0:
            raise ValueError(
                f"第 {index} 個關鍵點可見度超出範圍"
            )

        converted.append(
            SimpleNamespace(
                x=x,
                y=y,
                visibility=visibility
            )
        )

    return converted
