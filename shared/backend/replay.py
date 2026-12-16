"""Kinematic display only. Never change recorded grades or stored samples."""
import numpy as np
from thresholds import RULES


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
        if len(times)<5 or np.diff(times).max()>.25:
            continue
        raw=np.array([j[:8] for _,j in rows[lo:hi]])*[1,-1,-1]
        raw-=raw[:,6:8].mean(axis=1,keepdims=True)
        xyz=np.array([np.median(raw[max(0,k-1):k+2],axis=0) for k in range(len(raw))])
        def length(v):
            return float(np.median(np.linalg.norm(v,axis=-1)))
        shoulder=length(xyz[:,0]-xyz[:,1])/2
        trunk=length(xyz[:,:2].mean(axis=1))
        upper=length(xyz[:,2:4]-xyz[:,:2])
        fore=length(xyz[:,4:6]-xyz[:,2:4])
        if min(shoulder,trunk,upper,fore)<.04:
            continue
        ref=data.get("reference_axis")
        if ref is None:
            continue
        up=unit(np.array(ref)*[1,-1,-1])
        forward=unit(np.cross(np.median(xyz[:,0]-xyz[:,1],axis=0),up))
        side=unit(np.cross(up,forward))
        if np.linalg.norm(side)<.9:
            continue
        rules=data.get("thresholds",{}).get("rules",RULES)
        target=np.clip(95.,rules["upper_arm"]["ideal_min"],rules["upper_arm"]["ideal_max"])
        bend=np.radians(180-np.clip(155.,rules["elbow"]["ideal_min"],rules["elbow"]["ideal_max"]))
        inside = np.flatnonzero((times>=rep["start"]) & (times<=rep["end"]))
        observed=xyz[:,:2].mean(axis=1)
        angles=np.array([np.arccos(np.clip(unit(v)@up,-1,1)) for v in observed])
        smoothed=np.array([np.median(angles[max(0,k-2):k+3]) for k in inside])
        sway=int(inside[np.argmax(smoothed)]) if len(inside) else i-lo
        frames=[]
        for sec,pose in zip(times,xyz):
            # Smooth reference at the observed cadence, registered at the common peak.
            phase=(sec-times[0])/max(.001,rep["peak"]-times[0]) if sec<=rep["peak"] else (times[-1]-sec)/max(.001,times[-1]-rep["peak"])
            phase=.5-.5*np.cos(np.pi*phase)
            theta=np.radians(12+(target-12)*phase)
            guide=pose.copy()
            for k,sign in enumerate((1,-1)):
                guide[k]=up*trunk+sign*side*shoulder
                arm=forward*np.cos(theta)+sign*side*np.sin(theta)
                guide[k+2]=guide[k]+arm*upper
                # Flex mainly toward the head at rest and downward at the top.
                tangent=forward*np.sin(theta)-sign*side*np.cos(theta)
                flex=unit((1-phase)*up+phase*tangent)
                guide[k+4]=guide[k+2]+fore*(arm*np.cos(bend)+flex*np.sin(bend))
            frames.append([round(float(sec-times[0]),4),pose.round(4).tolist(),guide.round(4).tolist()])
        if screen:
            segment = next(k for k, group in segments.items() if rows is group)
            for f, sec in zip(frames,times):
                f.append(screen.get((segment,sec)))
        clips.append(dict(origin=float(times[0]),sway=round(float(times[sway]-times[0]),4),n=rep["rep"],group=rep["set_number"],peak=round(float(rep["peak"]-times[0]),4),
                          frames=frames,score=rep["rep_score"],grade=rep["grade"],mode=rep["torso_mode"],
                          torso=rep["torso"],hold=rep["torso_over_s"],torsoGrade=rep["torso_grade"],
                          left=rep["left"],right=rep["right"],notes=rep["notes"]))
    return dict(file_hash=data.get("file_hash"),clips=clips,total=len(data["reps"]),rules=data.get("thresholds",{}).get("rules",RULES))
