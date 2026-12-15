"""Experimental training-quality metrics, independent of the pass-rate denominator."""
from math import acos, degrees, dist
from statistics import mean, median, pstdev

import numpy as np
from thresholds import RULES
from backend.features import scalogram


def torso_axis(frame, visibility):
    points = frame.get("landmarks") or {}
    if any(points.get(i, {}).get("visibility",0) < visibility for i in (11,12,23,24)):
        return None
    w = frame["world_landmarks"]
    v = [w[11][a]+w[12][a]-w[23][a]-w[24][a] for a in "xyz"]
    size = dist(v,(0,0,0))
    return [x/size for x in v] if size > 1e-6 else None


POINTS = {"理想":100, "可以":80, "有疑慮":40, "不合格":0, "無法判讀":None}


# Separate from the nine-component workout quality index.
REP_POINTS = {"理想":100, "可以":85, "有疑慮":60, "不合格":0}


def weighted_grade(levels):
    if "無法判讀" in levels:
        return None, "無法判讀"
    score = mean(REP_POINTS[level] for level in levels)
    if "不合格" in levels or score < 60:
        return score, "不合格"
    if score >= 90 and "有疑慮" not in levels:
        return score, "理想"
    return score, "可以" if score >= 75 else "有疑慮"


def grade(name, value, target=None):
    if value is None:
        return "無法判讀"
    rule = RULES[name]
    low = rule["min"] if target is None else target
    gap = max(low-value, value-rule["max"])
    if value < low and "lower_margin" in rule:
        return "有疑慮" if gap <= rule["lower_margin"] else "不合格"
    if gap > 0:
        return "有疑慮" if gap <= rule["review_margin"] else "不合格"
    return "理想" if rule["ideal_min"] <= value <= rule["ideal_max"] else "可以"


def standing(frame, row, visibility):
    row["torso_visibility"] = min(frame["landmarks"].get(i,{}).get("visibility",0) for i in (11,12,23,24))
    axis = torso_axis(frame, visibility)
    row.update(axis=axis, hinge=None, horizontal=None)
    if axis is None:
        return
    w = frame["world_landmarks"]
    def point(i):
        return np.array([w[i][a] for a in "xyz"])
    def unit(v):
        n = np.linalg.norm(v)
        return v/n if n > 1e-6 else None
    if all(i in w and frame["landmarks"].get(i,{}).get("visibility",0)>=visibility for i in (25,26)):
        thigh = unit(point(23)+point(24)-point(25)-point(26))
        if thigh is not None:
            row["hinge"] = degrees(acos(np.clip(np.dot(axis,thigh),-1,1)))
    front = unit(np.cross(point(11)-point(12), axis))
    if front is None:
        return
    lateral = np.cross(axis, front)
    angles = {}
    for side, i, sign in (("left",11,1),("right",12,-1)):
        arm = unit(point(i+2)-point(i))
        if arm is None:
            return
        x,y = sign*np.dot(arm,lateral), np.dot(arm,front)
        if np.hypot(x,y) < .25 or x < 0:
            return
        angles[side] = round(float(np.degrees(np.arctan2(x,y))),2)
    row["horizontal"] = angles


def score_peak(rep, cycle, target):
    peak = min(cycle, key=lambda p: abs(p["time_seconds"]-rep["peak"]))
    if "horizontal" not in peak:
        return
    if peak["horizontal"] is None:
        rep["status"] = "unreadable"
        for s in ("left","right"):
            rep[s].update(lift=None,lift_passed=None)
        return
    for s, angle in peak["horizontal"].items():
        rep[s].update(lift=angle,lift_passed=target<=angle<=RULES["upper_arm"]["max"])
    if rep["status"] != "unreadable":
        rep["status"] = "correct" if all(rep[s]["lift_passed"] and rep[s]["elbow_passed"]
                                       for s in ("left","right")) else "incorrect"


class TorsoCalibration:
    """Use a stable low-arm window. Only recordings may use a shorter window."""
    def __init__(self):
        self.window = []
        self.axis = None
        self.span = 0.
        self.start = None

    @property
    def ready(self):
        return self.span >= RULES["calibration"]["max"]

    def add(self, row, t):
        if self.ready:
            return
        axis = row.get("axis") if row else None
        if (axis is None or row.get("torso_visibility",0) < RULES["torso_visibility"]["min"]
                or max(row["left_lift"],row["right_lift"]) > RULES["rest_lift"]["max"]):
            self.window.clear()
            return
        if self.window and not 0 < t-self.window[-1][0] <= RULES["gap"]["max"]:
            self.window.clear()
        self.window.append((t,axis))
        while len(self.window)>=5:
            span = round(t-self.window[0][0],6)
            if span < RULES["calibration"]["min"]:
                break
            vectors = np.array([a for _,a in self.window])
            middle = np.median(vectors,axis=0)
            middle /= max(1e-9,np.linalg.norm(middle))
            errors = np.degrees(np.arccos(np.clip(vectors@middle,-1,1)))
            if np.percentile(errors,95) <= RULES["torso"]["ideal_max"]:
                if span > self.span:
                    self.axis,self.span,self.start = middle.tolist(),span,self.window[0][0]
                break
            self.window.pop(0)


def assess_torso(rep, frames, calibration, short_ok):
    eligible = calibration.ready or (short_ok and calibration.axis is not None)
    rep.update(torso=None,torso_grade="無法判讀",torso_calibration_s=calibration.span,
               torso_mode=("完整校正" if calibration.ready else "短校正" if eligible else "校正不足"),
               torso_over_s=None,torso_warning_s=None)
    if not eligible or rep["status"]=="unreadable" or len(frames)<5:
        return
    rule = RULES["torso"]
    gap = RULES["gap"]["max"]
    hold = RULES["hold"]["min"]
    blocks, block = [], []
    total = len(frames)+sum(p.get("missing_before",0) for p in frames[1:])
    for p in frames:
        t = p["time_seconds"]
        if p.get("missing_before"):
            block = []
        if block and t-block[-1][0] > gap:
            return
        if p.get("axis") is None or p.get("torso_visibility",0)<RULES["torso_visibility"]["min"]:
            block = []
            continue
        if not block:
            blocks.append(block)
        angle = degrees(acos(np.clip(np.dot(calibration.axis,p["axis"]),-1,1)))
        block.append((t,angle))
    if sum(map(len,blocks)) < .8*total:
        return
    series = []
    longest = [0.,0.]
    limits = [rule["max"],rule["max"]+rule["review_margin"]]
    for block in blocks:
        if len(block)<5:
            continue
        values = [v for _,v in block]
        since = [None,None]
        for i,(t,_) in enumerate(block):
            value = median(values[max(0,i-2):i+3])
            series.append(value)
            for j,limit in enumerate(limits):
                if value <= limit:
                    since[j] = None
                else:
                    if since[j] is None:
                        since[j] = t
                    longest[j] = max(longest[j],round(t-since[j],6))
    if len(series)<.8*total:
        return
    p95 = round(float(np.percentile(series,95)),2)
    level = "理想" if p95<=rule["ideal_max"] else "可以"
    if p95>limits[0] and longest[0]>=hold:
        level = "有疑慮"
        if rep["grade"]=="理想":
            rep["grade"]="可以"
    if p95>limits[1] and longest[1]>=hold:
        level="不合格"
        rep.update(grade="不合格",status="incorrect")
    rep.update(torso=p95,torso_grade=level,torso_warning_s=longest[0],torso_over_s=longest[1])


def annotate(rep, cycle, target, calibration, short_ok):
    good = rep["status"] != "unreadable"
    for side in ("left","right"):
        rep[side]["grade"] = grade("elbow", rep[side]["elbow"] if good else None)
        rep[side]["lift_grade"] = grade("upper_arm", rep[side]["lift"] if good else None, target)
    levels = [rep[s][k] for s in ("left","right") for k in ("grade","lift_grade")]
    rep["rep_score"], rep["grade"] = weighted_grade(levels)
    if good:
        rep["status"] = "correct" if rep["grade"] in ("理想","可以") else "incorrect"
    delta = abs(rep["left"]["lift"]-rep["right"]["lift"]) if good else None
    rep["symmetry"] = round(delta,2) if good else None
    frames = [p for p in cycle if rep["start"] <= p["time_seconds"] <= rep["end"]]
    rep["torso"] = rep["speed"] = rep["elbow_control"] = None
    rep["hinge"] = rep["pause"] = rep["lowering"] = None
    if good and len(frames) >= 3:
        hips = [p.get("hinge") for p in frames]
        rep["hinge_coverage"] = round(100*sum(h is not None for h in hips)/len(hips),1)
        if None not in hips:
            rep["hinge"] = round(max(hips)-min(hips),2)
        signal = [(p["left_lift"]+p["right_lift"])/2 for p in frames]
        first = last = min(range(len(frames)), key=lambda i: abs(frames[i]["time_seconds"]-rep["peak"]))
        cutoff = signal[first]-5
        while first and signal[first-1]>=cutoff:
            first -= 1
        while last+1<len(signal) and signal[last+1]>=cutoff:
            last += 1
        rep["pause"] = round(frames[last]["time_seconds"]-frames[first]["time_seconds"],3)
        rep["lowering"] = round(rep["end"]-frames[last]["time_seconds"],3)
        speeds, controls = [], []
        for side in ("left","right"):
            speeds.extend(abs(b[side+"_lift"]-a[side+"_lift"])/(b["time_seconds"]-a["time_seconds"])
                          for a,b in zip(frames,frames[1:]))
            for p in frames:
                if p[side+"_wrist_visibility"] >= RULES["visibility"]["min"]:
                    controls.append(POINTS[grade("elbow",p[side+"_elbow"])])
        rep["speed"] = round(mean(speeds),3)
        if len(controls) >= len(frames)*1.6:
            rep["elbow_control"] = round(mean(controls),2)
    assess_torso(rep,frames,calibration,short_ok)
    rep["levels"] = (f"左肘{rep['left']['grade']}、右肘{rep['right']['grade']} · "
                     f"對稱{grade('symmetry',rep['symmetry'])} · 軀幹{rep['torso_grade']} · "
                     f"髖穩定{grade('hinge',rep['hinge'])} · 停頓{grade('pause',rep['pause'])} · 下放{grade('lowering',rep['lowering'])}")


def similarity(samples):
    spectra = []
    for side in ("left","right"):
        w = scalogram([dict(time_s=p["t"],segment_id=p["segment"],angle_deg=p[side+"_lift"])
                       for p in samples])
        if not w:
            return None
        power = np.nansum(np.array(w["power"],float),axis=1)
        if power.sum() <= 0:
            return None
        spectra.append(power/power.sum())
    return float(100*np.minimum(*spectra).sum())


def quality(reps, samples, target):
    valid = [r for r in reps if r["status"] != "unreadable"]
    if not valid:
        return None
    def average(seq):
        values = [v for v in seq if v is not None]
        return mean(values) if values else None

    def consistency(seq):
        x = [v for v in seq if v is not None]
        return max(0,100*(1-pstdev(x)/mean(x))) if len(x)>=2 and mean(x)>0 else None

    def band(key):
        return average(POINTS[grade(key,r[key])]
                       for r in valid)

    values = dict(elbow=average(r["elbow_control"] for r in valid),
                  upper_arm=mean(POINTS[r[s]["lift_grade"]] for r in valid for s in ("left","right")),
                  symmetry=band("symmetry"),torso=average(POINTS[r["torso_grade"]] for r in valid),
                  velocity=consistency(r["speed"] for r in valid),
                  hinge=band("hinge"),pause=band("pause"),lowering=band("lowering"),
                  wavelet=similarity(samples))
    weights = {k:RULES[k]["weight_pct"] for k,v in values.items() if v is not None}
    used = sum(weights.values())
    if not used:
        return None
    score = round(sum(values[k]*w for k,w in weights.items())/used,1)
    return dict(score=score, coverage=used, components={k:round(v,1) if v is not None else None
                                                       for k,v in values.items()})
