from pathlib import Path
import sys

# GitHub checkout shares one directory. Standalone archives include it locally.
_root = Path(__file__).resolve().parents[1]
_shared = _root / "shared"
if not _shared.is_dir():
    _shared = _root.parent / "shared"
if str(_shared) not in sys.path:
    sys.path.insert(0, str(_shared))
from thresholds import ELBOW_MIN, ELBOW_MAX

# action_checker.py

from math import isfinite

def check_elbow_angle(angle):
    """
    根據手肘角度判斷動作。
    使用 thresholds.csv 中的手肘內夾角範圍。
    """

    # 無法取得有效角度
    if angle is None or not isfinite(angle):
        return {
            "status": "unreadable",
            "message": "無法辨識手肘，請調整拍攝位置"
        }

    # 手肘彎曲過多
    if angle < ELBOW_MIN:
        return {
            "status": "incorrect",
            "message": "手肘彎曲過多，請稍微伸直"
        }

    # 手肘過直
    if angle > ELBOW_MAX:
        return {
            "status": "incorrect",
            "message": "手肘過直，請保持自然微彎"
        }

    # 符合設定的範圍
    return {
        "status": "correct",
        "message": "手肘角度符合設定"
    }
