"""Kinematic display only. Never change recorded grades or stored samples."""
import numpy as np
from thresholds import RULES
from backend.features import HORIZONTAL_ANGLE


def unit(v):
    return v/max(np.linalg.norm(v),1e-8)


def motion(data):
    if not data.get("reference_axis"):
        return dict(clips=[], total=len(data.get("reps", [])))
    samples = data.get("samples", [])
    screen = {(p["segment"],p["t"]):p["screen"] for p in samples if p.get("screen")}
    segments = {}
    for p in samples:
        j = p.get("joints")
        if j and all(j[:8]):
            segments.setdefault(p["segment"],[]).append((p["t"],j))
    # The calibration stores only a longitudinal axis. Estimate a single
    # shoulder direction and segment lengths for the recording, never the
    # instantaneous bend, wrist direction or pelvic rotation of the subject.
    snapshot = (data.get("thresholds") or {}).get("rules") or {}
    rules = {key: {**rule, **snapshot.get(key, {})} for key, rule in RULES.items()}
    def ideal(key):
        rule = rules[key]
        low = max(rule["min"], rule["ideal_min"])
        return (low + rule["ideal_max"]) / 2

    target = ideal("upper_arm")
    elbow = ideal("elbow")
    # Pre-snapshot recordings have no documented scoring profile. Retain
    # their historical illustration, without claiming a horizontal score.
    if not snapshot and not data.get("scoring_version") and not any(
            r.get("peak_angle_definition") for r in data["reps"]):
        target, elbow = 95., 155.
    bend = np.radians(180 - elbow)
    rest = rules["rest_lift"]["max"] / 2
    empty = dict(clips=[], total=len(data["reps"]))
    if not segments:
        return empty
    axes = np.array([1, -1, -1])
    up = unit(np.asarray(data["reference_axis"]) * axes)
    body = np.array([j[:8] for rows in segments.values() for _, j in rows]) * axes
    if not np.isfinite(body).all() or not np.isfinite(up).all():
        return empty
    forward = unit(np.cross(np.median(body[:, 0] - body[:, 1], axis=0), up))
    side = unit(np.cross(up, forward))
    def length(v):
        return np.median(np.linalg.norm(v, axis=-1), axis=0)
    shoulder = length(body[:,0] - body[:,1]) / 2
    hip = length(body[:,6] - body[:,7]) / 2
    trunk = length(body[:,:2].mean(axis=1) - body[:,6:8].mean(axis=1))
    upper = length(body[:,2:4] - body[:,:2])
    fore = length(body[:,4:6] - body[:,2:4])
    if np.linalg.norm(side) < .9 or min(shoulder, hip, trunk, *upper, *fore) < .04:
        return empty
    # Camera coordinates do not supply a gravity vector. In the free 3D
    # view use a common hip-centred frame for BOTH poses. A shallow or
    # upright calibration needs a demonstration hinge, not a new score.
    pitch = np.arctan2(-forward[1], up[1])
    hinge = np.clip(pitch, np.pi / 4, np.pi / 2)
    down = forward * np.sin(hinge) - up * np.cos(hinge)
    ahead = up * np.sin(hinge) + forward * np.cos(hinge)
    display = np.stack((side, -down, ahead))

    # Preserve the scored atan2 in the transverse projection. Add the
    # longitudinal component needed to level the elbow with the shoulder.
    # Near a horizontal back, exact levelling is singular for targets
    # other than 90 deg. Taper that correction instead of twisting the arm.
    theta = np.radians(target)
    level_limit = np.radians(60)
    correction = (np.tan(hinge) if hinge <= level_limit else
                  np.tan(level_limit) * np.cos(hinge) / np.cos(level_limit))
    paths = []
    for sign in (1, -1):
        peak_arm = unit(sign * side * np.sin(theta) +
                        (forward + correction * up) * np.cos(theta))
        across = unit(peak_arm - down * (peak_arm @ down))
        stop = np.arccos(np.clip(peak_arm @ down, -1, 1))
        start = np.arcsin(np.clip(np.sin(np.radians(rest)) /
                                   max(abs(across @ side), 1e-8), 0, 1))
        paths.append((across, start, stop))

    clips = []
    for rep in data["reps"]:
        if rep["status"]=="unreadable":
            continue
        rows = next((r for r in segments.values() if r[0][0]<=rep["peak"]<=r[-1][0]),[])
        if len(rows)<5:
            continue
        t=np.array([r[0] for r in rows])
        i=int(np.argmin(abs(t-rep["peak"])))
        if abs(t[i]-rep["peak"])>.12:
            continue
        # Leave context on both sides of the rep counter's hysteresis thresholds.
        lo,hi=np.searchsorted(t,[rep["start"]-.48,rep["end"]+.18])
        times=t[lo:hi]
        if len(times)<5 or np.diff(times).max()>rules["gap"]["max"]:
            continue
        raw=np.array([j[:8] for _,j in rows[lo:hi]], dtype=float)*axes
        raw-=raw[:,6:8].mean(axis=1,keepdims=True)
        xyz=np.array([np.median(raw[max(0,k-1):k+2],axis=0) for k in range(len(raw))])
        # score_peak evaluates the nearest unsmoothed sample.
        peak_index = i - lo
        if not 0 <= peak_index < len(times):
            continue
        xyz[peak_index] = raw[peak_index]
        peak_time = times[peak_index]
        inside = np.flatnonzero((times>=rep["start"]) & (times<=rep["end"]))
        observed=xyz[:,:2].mean(axis=1)
        angles=np.array([np.arccos(np.clip(unit(v)@up,-1,1)) for v in observed])
        smoothed=np.array([np.median(angles[max(0,k-2):k+3]) for k in inside])
        sway=int(inside[np.argmax(smoothed)]) if len(inside) else i-lo
        frames=[]
        for sec,pose in zip(times,xyz):
            # Smooth reference at the observed cadence, registered at the common peak.
            if sec == peak_time:
                phase = 1.
            elif sec < peak_time:
                phase = (sec - times[0]) / (peak_time - times[0])
            else:
                phase = (times[-1] - sec) / (times[-1] - peak_time)
            phase = .5 - .5 * np.cos(np.pi * phase)
            guide = np.empty_like(pose)
            for k, sign in enumerate((1, -1)):
                guide[k+6] = sign * side * hip
                guide[k] = up * trunk + sign * side * shoulder
                across, start, stop = paths[k]
                swing = start + (stop - start) * phase
                # Both segments sweep in one fixed plane. The forearm
                # trails the upper arm instead of rotating toward the head.
                arm = down * np.cos(swing) + across * np.sin(swing)
                wrist = down * np.cos(swing - bend) + across * np.sin(swing - bend)
                guide[k+2] = guide[k] + upper[k] * arm
                guide[k+4] = guide[k+2] + fore[k] * wrist
            frames.append([round(float(sec-times[0]),4),pose.round(4).tolist(),guide.round(4).tolist()])
        if screen:
            segment = next(k for k, group in segments.items() if rows is group)
            for f, sec in zip(frames,times):
                f.append(screen.get((segment,sec)))
        clips.append(dict(origin=float(times[0]),sway=round(float(times[sway]-times[0]),4),n=rep["rep"],group=rep["set_number"],peak=round(float(peak_time-times[0]),4),
                          displayBasis=display.tolist(), normalized=bool(abs(hinge-pitch) > 1e-6),
                          horizontal=rep.get("peak_angle_definition") == HORIZONTAL_ANGLE,
                          targetArm=target, targetElbow=elbow, status=rep["status"],
                          frames=frames,score=rep.get("rep_score"),grade=rep.get("grade"),mode=rep.get("torso_mode"),
                          torso=rep.get("torso"),hold=rep.get("torso_over_s"),torsoGrade=rep.get("torso_grade"),
                          left=rep["left"],right=rep["right"],notes=rep.get("notes",[])))
    return dict(file_hash=data.get("file_hash"),clips=clips,total=len(data["reps"]),rules=rules)
