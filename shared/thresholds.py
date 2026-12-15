"""Load the editable CSV once per server start."""
import csv
import math
from pathlib import Path


def load_profile(path, exercise="bent_over_reverse_fly"):
    rules = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["exercise"] != exercise:
                continue
            metric = row["metric"]
            if metric in rules:
                raise ValueError(f"重複設定 {exercise}.{metric}")
            rule = {k: float(row[k]) for k in ("min","max","ideal_min","ideal_max","weight_pct","review_margin","lower_margin")
                    if (row.get(k) or "").strip()}
            if not all(math.isfinite(x) for x in rule.values()) or rule["weight_pct"] < 0:
                raise ValueError(f"無效設定 {metric}")
            rules[metric] = rule
    if not math.isclose(sum(r["weight_pct"] for r in rules.values()), 100):
        raise ValueError("權重總和必須為 100")
    for name in ("elbow", "symmetry", "torso", "upper_arm", "hinge", "pause", "lowering"):
        r = rules[name]
        if r["review_margin"] < 0 or not 0 <= r["min"] <= r["ideal_min"] <= r["ideal_max"] <= r["max"] <= 180:
            raise ValueError(f"{name} 的理想區間必須在合格範圍內")
    if not (25 <= rules["upper_arm"]["min"] <= 90 and rules["upper_arm"]["max"] >= 90
            and 0 < rules["attempt"]["min"] <= rules["upper_arm"]["min"]
            and 0 <= rules["visibility"]["min"] <= 1 and 0 < rules["gap"]["max"] <= 60):
        raise ValueError("請檢查 thresholds.csv 的幅度與追蹤設定")
    if not (0 < rules["torso_visibility"]["min"] <= 1 and
            0 < rules["calibration"]["min"] <= rules["calibration"]["max"] <= 30 and
            0 < rules["rest_lift"]["max"] < rules["upper_arm"]["min"] and
            0 < rules["hold"]["min"] <= 10):
        raise ValueError("請檢查軀幹追蹤與校正設定")
    return rules


RULES = load_profile(Path(__file__).with_suffix(".csv"))
ELBOW_MIN = RULES["elbow"]["min"]
ELBOW_MAX = RULES["elbow"]["max"]
TARGET_LIFT = RULES["upper_arm"]["min"]
MIN_VISIBILITY = RULES["visibility"]["min"]
MAX_TRACKING_GAP_SECONDS = RULES["gap"]["max"]
ATTEMPT_RISE = RULES["attempt"]["min"]


def snapshot(lift=TARGET_LIFT):
    return dict(exercise="bent_over_reverse_fly", elbow_min=ELBOW_MIN, elbow_max=ELBOW_MAX, lift_min=lift,
                min_visibility=MIN_VISIBILITY, gap=MAX_TRACKING_GAP_SECONDS,
                attempt_rise=ATTEMPT_RISE, rules={**RULES, "upper_arm":dict(RULES["upper_arm"],min=lift)})
