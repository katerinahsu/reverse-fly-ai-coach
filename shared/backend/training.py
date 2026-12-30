"""One streaming counter for camera frames and recorded files."""
from collections import Counter
from backend.quality import annotate, quality, standing, score_peak, TorsoCalibration
from thresholds import ELBOW_MIN, ELBOW_MAX, snapshot
from contextlib import closing
from statistics import median
from backend.features import ANALYSIS_VERSION, COUNT_ANGLE, HORIZONTAL_ANGLE
from backend.analysis import (ATTEMPT_RISE, MAX_TRACKING_GAP_SECONDS, MIN_VISIBILITY,
                              TARGET_LIFT, MAX_DURATION_MS, measure_recorded_pose,
                              score_recording, iter_pose_frames)


def explain(rep, target_lift):
    errors, notes = set(), []
    if rep["tracking_lost"]:
        return [], [f"追蹤中斷超過 {MAX_TRACKING_GAP_SECONDS} 秒"]
    if rep["left"]["lift"] is None:
        return [], ["肩髖定位或上臂投影不足"]
    for key, name in [('left','左'), ('right','右')]:
        side = rep[key]
        angle = side['elbow']
        if angle is None:
            notes.append(name+'手腕追蹤不足')
        elif not side['elbow_passed']:
            bent = angle < ELBOW_MIN
            errors.add('elbow_too_bent' if bent else 'elbow_too_straight')
            notes.append(name+'肘'+('低於下限' if bent else '高於上限')+
                         f"{abs(angle-(ELBOW_MIN if bent else ELBOW_MAX)):.2f}°")
        if side["lift"] > snapshot()["rules"]["upper_arm"]["max"]:
            errors.add("over_raise")
            notes.append(name+"側水平外展超過上限")
        elif not side['lift_passed']:
            errors.add('low_raise')
            notes.append(f"{name}側幅度差 {target_lift-side['lift']:.2f}°")
    return sorted(errors) if rep['status']=='incorrect' else [], notes


def measure(frame):
    row = measure_recorded_pose(frame)
    if row is not None:
        standing(frame, row, MIN_VISIBILITY)
        # Hip-relative world coordinates only. No face, audio or source frames.
        ids = (11,12,13,14,15,16,23,24)
        world = frame["world_landmarks"]
        row["joints"] = [
            [round(world[i][a],4) for a in "xyz"]
            if i in world and frame["landmarks"].get(i,{}).get("visibility",0)>=MIN_VISIBILITY
            else None for i in ids
        ]
    return row


class Workout:
    def __init__(self, target_lift=TARGET_LIFT):
        self.calibration = TorsoCalibration()
        self.short_ok = False
        self.calibration_group = None
        self.target_lift = target_lift
        self.samples, self.reps, self.cycle = [], [], []
        self.missed = 0
        self.section = self.origin = self.last = None
        self.segment = self.readable = 0
        self.low, self.high = 90., 0.

    def feed(self, row, timestamp, section=(1, 0), *, max_reps=None):
        if self.last is not None and timestamp <= self.last:
            return
        if self.origin is None:
            self.origin = timestamp
        if section != self.section:
            self.missed = 0
            self.cycle.clear()
            self.low, self.high = 90., 0.
        if section != self.section or timestamp-self.last > MAX_TRACKING_GAP_SECONDS:
            self.segment += 1
        self.section, self.last = section, timestamp
        t = round(timestamp-self.origin, 6)
        sample = dict(t=t, segment=self.segment)
        for side in ('left','right'):
            sample[side+'_lift'] = round(row[side+'_lift'],4) if row else None
            wrist_ok = row and row[side+'_wrist_visibility'] >= MIN_VISIBILITY
            sample[side+'_elbow'] = row[side+'_elbow'] if wrist_ok else None
        if row and row.get("joints"):
            sample["joints"] = row["joints"]
            if "screen" in row:
                sample["screen"] = row["screen"]
        self.samples.append(sample)
        if not row:
            self.missed += 1
            return
        self.readable += 1
        self.cycle.append(dict(row, time_seconds=t, missing_before=self.missed))
        self.missed = 0
        # Only check the full hysteresis rule on a return toward the bottom.
        tail = self.cycle[-3:]
        value = median((r['left_lift']+r['right_lift'])/2 for r in tail)
        self.low = min(self.low, value)
        self.high = max(self.high, value)
        if self.high-self.low < ATTEMPT_RISE or value > self.low+ATTEMPT_RISE:
            # Bound idle time without discarding an ongoing lift.
            if self.high-self.low < ATTEMPT_RISE and len(self.cycle)>180:
                self.cycle = self.cycle[-90:]
                self.low = self.high = value
            return
        found = score_recording(self.cycle, target_lift=self.target_lift)['reps']
        if not found:
            return
        for rep in (found if max_reps is None else found[:max_reps]):
            # Use the same nearest sample as score_peak, including its legacy fallback.
            peak = min(self.cycle, key=lambda row: abs(row['time_seconds'] - rep['peak']))
            rep['peak_angle_definition'] = HORIZONTAL_ANGLE if 'horizontal' in peak else COUNT_ANGLE
            score_peak(rep, self.cycle, self.target_lift)
            rep.update(rep=len(self.reps)+1, set_number=section[0])
            annotate(rep, self.cycle, self.target_lift, self.calibration, self.short_ok)
            rep['errors'], rep['notes'] = explain(rep, self.target_lift)
            if rep["torso"] is not None:
                rep["notes"].append(f"軀幹 P95 {rep['torso']:.2f}°（{rep['torso_mode']}）")
            else:
                rep["notes"].append("軀幹資料不足，僅依手臂評分")
            if rep["torso_grade"] == "不合格":
                rep["errors"].append("unstable_torso")
                rep["notes"].append("疑似軀幹代償，整下不合格")
            elif rep["torso_grade"] == "有疑慮":
                rep["notes"].append("軀幹偏移持續過大，最高為可以")
            elif rep["grade"] == "可以" and rep["rep_score"] >= 90:
                rep["notes"].append("含有疑慮項目，最高為可以")
            if rep["grade"] == "不合格" and rep["torso_grade"] != "不合格":
                rep["notes"].append("單項不合格，整下不合格")
            self.reps.append(rep)
        self.cycle = self.cycle[-3:]
        self.low = self.high = value

    def result(self):
        counts = Counter(r['status'] for r in self.reps)
        good, bad = counts['correct'], counts['incorrect']
        ideal = sum(r["grade"]=="理想" for r in self.reps)
        return dict(reference_axis=self.calibration.axis, analysis_version=ANALYSIS_VERSION, count_angle_definition=COUNT_ANGLE,
                    scoring_version="weighted-torso-v2", ideal_reps=ideal, ideal_rate=round(100*ideal/(good+bad),1) if good+bad else None,
                    quality_index=quality(self.reps, self.samples, self.target_lift),
                    reps=self.reps, total_reps=len(self.reps), scored_reps=good+bad,
                    passed_reps=good, failed_reps=bad, unreadable_reps=counts['unreadable'],
                    pass_rate=round(100*good/(good+bad),1) if good+bad else None,
                    thresholds=snapshot(self.target_lift),
                    target_lift=self.target_lift, readable_frames=self.readable,
                    total_frames=len(self.samples), duration=self.samples[-1]['t'] if self.samples else 0,
                    samples=self.samples)


def recording(path, *, target_lift=TARGET_LIFT):
    workout = Workout(target_lift)
    rows = []
    with closing(iter_pose_frames(path, max_duration_ms=MAX_DURATION_MS)) as frames:
        for frame in frames:
            row = measure(frame)
            if row and all(row.get("joints", [])):
                row["screen"] = [[round(frame["landmarks"][i][c], 5) for c in "xy"]
                                 for i in (11,12,13,14,15,16,23,24)]
            rows.append((frame["timestamp"], row))
    result=score_rows(rows,workout)
    import hashlib
    with open(path,"rb") as video:
        result["file_hash"]=hashlib.file_digest(video,"sha256").hexdigest()
    return result


def score_rows(rows,workout):
    workout.short_ok = True
    for t,row in rows:
        workout.calibration.add(row,t)
        if workout.calibration.ready:
            break
    for t,row in rows:
        workout.feed(row,t)
    return workout.result()
