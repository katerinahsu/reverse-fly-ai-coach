"""One streaming counter for camera frames and recorded files."""
from collections import Counter
from contextlib import closing
from statistics import median
from backend.analysis import (ATTEMPT_RISE, MAX_TRACKING_GAP_SECONDS, MIN_VISIBILITY,
                              TARGET_LIFT, MAX_DURATION_MS, measure_recorded_pose,
                              score_recording, iter_pose_frames)


def explain(rep, target_lift):
    errors, notes = set(), []
    if rep["tracking_lost"]:
        return [], ["追蹤中斷超過 0.25 秒"]
    for key, name in [('left','左'), ('right','右')]:
        side = rep[key]
        angle = side['elbow']
        if angle is None:
            notes.append(name+'手腕追蹤不足')
        elif not side['elbow_passed']:
            bent = angle < 150
            errors.add('elbow_too_bent' if bent else 'elbow_too_straight')
            notes.append(name+'肘'+('低於下限' if bent else '高於上限')+
                         f"{abs(angle-(150 if bent else 170)):.2f}°")
        if not side['lift_passed']:
            errors.add('low_raise')
            notes.append(f"{name}側幅度差 {target_lift-side['lift']:.2f}°")
    return sorted(errors) if rep['status']=='incorrect' else [], notes


class Workout:
    def __init__(self, target_lift=TARGET_LIFT):
        self.target_lift = target_lift
        self.samples, self.reps, self.cycle = [], [], []
        self.section = self.origin = self.last = None
        self.segment = self.readable = 0
        self.low, self.high = 90., 0.

    def feed(self, row, timestamp, section=(1, 0)):
        if self.last is not None and timestamp <= self.last:
            return
        if self.origin is None:
            self.origin = timestamp
        if section != self.section:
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
        self.samples.append(sample)
        if not row:
            return
        self.readable += 1
        self.cycle.append(dict(row, time_seconds=t))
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
        for rep in found:
            rep.update(rep=len(self.reps)+1, set_number=section[0])
            rep['errors'], rep['notes'] = explain(rep, self.target_lift)
            self.reps.append(rep)
        self.cycle = self.cycle[-3:]
        self.low = self.high = value

    def result(self):
        counts = Counter(r['status'] for r in self.reps)
        good, bad = counts['correct'], counts['incorrect']
        return dict(reps=self.reps, total_reps=len(self.reps), scored_reps=good+bad,
                    passed_reps=good, failed_reps=bad, unreadable_reps=counts['unreadable'],
                    pass_rate=round(100*good/(good+bad),1) if good+bad else None,
                    target_lift=self.target_lift, readable_frames=self.readable,
                    total_frames=len(self.samples), duration=self.samples[-1]['t'] if self.samples else 0,
                    samples=self.samples)


def recording(path, *, target_lift=TARGET_LIFT):
    workout = Workout(target_lift)
    with closing(iter_pose_frames(path, max_duration_ms=MAX_DURATION_MS)) as frames:
        for frame in frames:
            workout.feed(measure_recorded_pose(frame), frame['timestamp'])
    return workout.result()
