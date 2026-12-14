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
    (70,150,1,100), (80,170,1,100), (69,160,1,0),
    (80,149,1,0), (80,171,1,0), (80,160,.2,None)])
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
    assert data['dumbbell_weight_kg']==2.5 and data['pass_rate']==100
    Request.session={'user_id':'unrelated'}
    with pytest.raises(reports.HTTPException) as error:
        reports.detail(sid,Request())
    assert error.value.status_code==404
