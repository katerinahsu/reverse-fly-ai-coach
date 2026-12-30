"""Compare the browser calibration against the existing Python reference.
Use python3 scripts/check_local_calibration.py with Node.js 20+ installed.
No camera or web server is required.
"""
import contextlib
import io
import json
import math
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "shared/frontend"))
from vision.calibration import MotionCalibration
from vision.pose_quality import PoseQualityTracker


def sample(t, angle=0, left=0.95, right=0.8, missing=False):
    if missing:
        return dict(timestamp_ms=t, landmarks=[], world_landmarks=[])
    points = [dict(x=.5, y=.5, z=0, visibility=left if i%2 else right)
              for i in range(33)]
    world = [dict(x=0, y=0, z=0, visibility=1) for i in range(33)]
    for i in (11,12):
        world[i+12].update(y=.5)
        world[i+2].update(x=.2*math.sin(math.radians(angle)),
                          y=.2*math.cos(math.radians(angle)))
    return dict(timestamp_ms=t, landmarks=points, world_landmarks=world)


def run_cases():
    cases = {
        "pass": [sample(t, 55 if 2500<=t<3200 else 0)
                 for t in range(0, 5000, 125)],
        "capture_gap": [sample(t, 55 if t>=2500 else 0)
                         for t in list(range(0, 3000, 125))+[4000,4125]],
        "no_person": [sample(t, missing=True) for t in range(0, 2000, 125)],
        "switch": [sample(t, left=.8 if t<500 else .95,
                          right=.95 if t<500 else .8) for t in range(0, 3000, 125)],
        "timeout_retry": [sample(t) for t in range(0, 19500, 125)],
        "low_visibility": [sample(t, 55 if t>=2500 else 0, left=.2 if t>=3000 else .95,
                                  right=.2 if t>=3000 else .8)
                           for t in range(0, 4000, 125)],
    }
    js = """
        import fs from 'node:fs';
        const {LocalCalibration}=await import('data:text/javascript;base64,'+
            fs.readFileSync('./shared/frontend/static/js/local_calibration.js').toString('base64'));
        const cases=JSON.parse(fs.readFileSync(0,'utf8'));
        const results={};
        for(const [name,frames] of Object.entries(cases)){
            const local=new LocalCalibration();local.start();
            results[name]=frames.map(f=>local.update(f));
        }
        console.log(JSON.stringify(results));
    """
    actual = json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e", js],
        cwd=root, input=json.dumps(cases), text=True))
    checks = 0
    for name, frames in cases.items():
        tracker, cal = PoseQualityTracker(), MotionCalibration()
        statuses = []
        for f, r in zip(frames, actual[name]):
            t=f["timestamp_ms"]/1000
            with contextlib.redirect_stdout(io.StringIO()):
                if cal.retry_due(t):
                    tracker.reset()
                    cal.reset()
                pose=dict(timestamp=t, detected=bool(f["landmarks"]),
                          landmarks=dict(enumerate(f["landmarks"])),
                          world_landmarks=dict(enumerate(f["world_landmarks"])))
                q=tracker.update(pose, allow_reselect=cal.status=="WAIT_START")
                pose["quality"]=q
                c=cal.update(pose)
            assert r["quality_status"]==q["status"], (name,t,r,q)
            assert r["usable"]==q["usable"], (name,t,r,q)
            assert r["selected_side"]==q["locked_side"], (name,t,r,q)
            for key in ("status","passed","failure_reason"):
                assert r["calibration"][key]==c[key], (name,t,key,r,c)
            for key in ("baseline_angle","peak_angle","valid_ratio","arm_raise_angle","torso_angle"):
                a,b=r["calibration"][key],c[key]
                assert (a is b if a is None or b is None else abs(a-b)<1e-5), (name,t,key,a,b)
            statuses.append(c["status"])
            checks += 1
        if name=="pass": assert "PASSED" in statuses
        if name in ("capture_gap","timeout_retry","low_visibility"): assert "FAILED" in statuses
        print("PASS:", name)
    print(f"PASS: {checks} calibration samples agree with Python")


if __name__ == "__main__":
    run_cases()
