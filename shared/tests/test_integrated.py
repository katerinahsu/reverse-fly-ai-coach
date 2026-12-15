"""Exercise the same stream, report persistence and signal processing as the UI."""
import sys
from pathlib import Path
from uuid import uuid4

import numpy as np
import pytest

root = Path(__file__).resolve().parents[2]
project = root if (root/'opencv_mediapipe').is_dir() else root/'reverse-fly-ai-coach'
sys.path.insert(0, str(project))
from backend.training import Workout
from backend.features import features
from backend import reports


def attempt(lift=80, elbow=160, wrist=1):
    w = Workout()
    for i, value in enumerate([5]*10 + [lift]*12 + [5]*10):
        row = {'time_seconds': i/15}
        for side in ('left','right'):
            row[side+'_elbow'] = elbow
            row[side+'_lift'] = value
            for joint in ('shoulder','elbow','wrist'):
                row[side+'_'+joint+'_visibility'] = wrist if joint=='wrist' else 1
        w.feed(row,i/15)
    return w


@pytest.mark.parametrize('lift,angle,wrist,rate',[
    (80,150,1,100), (80,170,1,100), (79,160,1,100),
    (80,134.99,1,0), (80,135,1,100), (80,149,1,100), (80,171,1,0), (80,160,.2,None)])
def test_thresholds(lift,angle,wrist,rate):
    result = attempt(lift,angle,wrist).result()
    assert result['total_reps']==1
    assert result['pass_rate']==rate


def test_wavelet_and_breaks():
    t = np.arange(301)/30
    x = 150+10*np.sin(2*np.pi*t)
    rows = [dict(t=a,segment=1,left_elbow=b,right_elbow=b,left_lift=b,right_lift=b)
            for a,b in zip(t,x)]
    rows[10]['right_elbow']=None
    rows[-1]['segment']=2
    left,right,*_ = features(rows)['series']
    assert right['samples'][11]['velocity_deg_s'] is None
    assert left['samples'][-1]['velocity_deg_s'] is None
    assert left['statistics']['std_angle_deg']==pytest.approx(np.std(x))
    w = left['wavelet']
    power=np.array(w['power'],float)
    assert np.isnan(power[:,0]).all()
    assert w['frequency_hz'][np.argmax(np.nansum(power,axis=1))]==pytest.approx(1,abs=.1)


def test_saved_workout_is_idempotent_and_private():
    owner='test_user_001'
    token=str(uuid4())
    plan=reports.Plan(dumbbell_weight_kg=2.5,target_reps=1,target_sets=1)
    result=attempt().result()
    sid=reports.save(owner,token,'live',plan,result)
    assert reports.save(owner,token,'live',plan,result)==sid
    class Request:
        session={'user_id':owner}
    data=reports.detail(sid,Request())
    assert data['thresholds']['elbow_min'] == 135
    assert data['thresholds']['elbow_max'] == 170
    assert data['dumbbell_weight_kg']==2.5 and data['pass_rate']==100
    Request.session={'user_id':'unrelated'}
    with pytest.raises(reports.HTTPException) as error:
        reports.detail(sid,Request())
    assert error.value.status_code==404


def test_grades_and_missing_weights():
    from backend.quality import grade
    assert [grade("elbow",x) for x in (None,134,135,149,150,170,171)] == [
        "無法判讀","有疑慮","可以","可以","理想","理想","有疑慮"]
    assert grade("symmetry",8)=="理想" and grade("symmetry",15)=="可以"
    assert grade("torso",11)=="有疑慮"
    assert [grade("elbow",x) for x in (119,120,175,176)] == ["不合格","有疑慮","有疑慮","不合格"]
    assert [grade("upper_arm",x) for x in (69,70,80,90)] == ["不合格","有疑慮","可以","理想"]
    result=attempt(elbow=138).result()
    assert result["pass_rate"]==100
    assert result["quality_index"]["components"]["torso"] is None
    assert result["quality_index"]["coverage"]<100
    assert attempt(wrist=.1).result()["quality_index"] is None

def test_standing_geometry_and_rates():
    from backend.quality import standing
    world = {11:(1,-1,0),12:(-1,-1,0),13:(2,-1,.2),14:(-2,-1,0),
             23:(1,0,0),24:(-1,0,0),25:(1,1,0),26:(-1,1,0)}
    frame = dict(world_landmarks={i:dict(zip("xyz",p)) for i,p in world.items()},
                 landmarks={i:dict(visibility=1) for i in world})
    row = {}
    standing(frame,row,.5)
    assert row["horizontal"] == {"left":101.31,"right":90}
    assert row["hinge"] == 0
    frame["landmarks"][23]["visibility"]=0
    standing(frame,row,.5)
    assert row["horizontal"] is None
    assert attempt(90).result()["ideal_rate"] == 100
    assert attempt(80).result()["ideal_rate"] == 100
    assert attempt(wrist=.1).result()["ideal_rate"] is None


@pytest.mark.parametrize("levels,score,grade",[
    (["理想"]*3+["有疑慮"],90,"可以"),
    (["理想"]*3+["不合格"],75,"不合格"),
    (["理想"]*2+["可以"]*2,92.5,"理想"),
    (["可以"]*4,85,"可以"),
    (["有疑慮"]*4,60,"有疑慮"),
    (["無法判讀"]+["理想"]*3,None,"無法判讀"),
])
def test_weighted_limits(levels,score,grade):
    from backend.quality import weighted_grade
    assert weighted_grade(levels)==(score,grade)


def test_weighted_rates():
    w = Workout()
    for lift,angle,wrist in [(90,150,1),(79,160,1),(80,130,1),(60,160,1),(90,160,.1)]:
        w.reps.extend(attempt(lift,angle,wrist).reps)
    result = w.result()
    assert result["pass_rate"]==50 and result["ideal_rate"]==25
    assert result["scored_reps"]==4 and result["total_reps"]==5


def torso_row(deg=0, visibility=1):
    return dict(axis=[float(np.sin(np.radians(deg))),float(np.cos(np.radians(deg))),0],
                torso_visibility=visibility,left_lift=5,right_lift=5)


def test_countdown_not_counted():
    key = ("torso_preview", str(uuid4()))
    try:
        for i in range(21):
            data = dict(timestamp=i/10,measurement=torso_row())
            reports.live_frame(*key,1,0,data,True)
            assert data["torso_ready"] == (i==20)
        assert not reports.active[key][1].samples
        data = dict(timestamp=3,measurement=torso_row())
        reports.live_frame(*key,2,0,data,True)
        assert not data["torso_ready"]
    finally:
        reports.active.pop(key,None)


@pytest.mark.parametrize("angles,expected",[
    ([0]*10+[45]+[0]*10,"理想"),
    ([0]*8+[20]*4+[0]*9,"理想"),
    ([12]*21,"可以"),
    ([18]*21,"不合格"),
    ([15]*21,"可以"),
    ([10]*21,"理想")
])
def test_torso_hold(angles,expected):
    from backend.quality import TorsoCalibration,assess_torso
    c = TorsoCalibration()
    for i in range(41):
        c.add(torso_row(),i/20)
    rep = dict(status="correct",grade="理想",rep_score=100)
    frames=[dict(time_seconds=i/20,**torso_row(a)) for i,a in enumerate(angles)]
    assess_torso(rep,frames,c,False)
    assert rep["grade"]==expected and rep["rep_score"]==100
    assert (rep["status"]=="incorrect") == (expected=="不合格")


def test_torso_missing_and_short_calibration():
    from backend.quality import TorsoCalibration,assess_torso
    c=TorsoCalibration()
    for i in range(11):
        c.add(torso_row(),i/20)
    rep=dict(status="correct",grade="理想")
    frames=[dict(time_seconds=i/20,**torso_row(18)) for i in range(21)]
    assess_torso(rep,frames,c,False)
    assert rep["torso"] is None
    for f in frames[::3]:
        f["torso_visibility"]=.6
    assess_torso(rep,frames,c,True)
    assert rep["torso_mode"]=="短校正" and rep["torso"] is None and rep["grade"]=="理想"


def test_torso_gap_breaks_hold():
    from backend.quality import TorsoCalibration,assess_torso
    c=TorsoCalibration()
    for i in range(41):
        c.add(torso_row(),i/20)
    rep=dict(status="correct",grade="理想")
    frames=[dict(time_seconds=i/30,**torso_row(20)) for i in range(13) if i!=6]
    frames[6]["missing_before"]=1
    assess_torso(rep,frames,c,False)
    assert rep["torso_over_s"] < .2 and rep["grade"]=="理想"
