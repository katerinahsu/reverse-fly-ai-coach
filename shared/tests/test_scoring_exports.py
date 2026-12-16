"""Integration contracts for counter samples, scoring peaks and exports."""
import csv
from contextlib import closing
import io
import json
from uuid import uuid4
import zlib

from test_history_consistency import api
from backend import reports
from backend.training import Workout
from backend.features import COUNT_ANGLE, HORIZONTAL_ANGLE


def workout(horizontal):
    w = Workout()
    for i, lift in enumerate([5]*15 + [65]*15 + [5]*15):
        row = {'horizontal': horizontal}
        for side in ('left', 'right'):
            row[side+'_lift'] = lift
            row[side+'_elbow'] = 160
            for joint in ('shoulder', 'elbow', 'wrist'):
                row[f'{side}_{joint}_visibility'] = 1
        w.feed(row, i/15)
    return w.result()


def save(data):
    plan = reports.Plan(target_sets=1, target_reps=1, rest_seconds=0, dumbbell_weight_kg=2.5)
    return reports.save('alice', str(uuid4()), 'live', plan, data)


def test_distinct_peak_and_count_angles(api):
    result = workout({'left': 90, 'right': 92})
    assert result['total_reps'] == 1
    sid = save(result)
    with closing(reports.connect()) as db:
        blob, = db.execute('SELECT payload FROM training_details WHERE session_id=?', (sid,)).fetchone()
    stored = json.loads(zlib.decompress(blob))
    assert stored['count_angle_definition'] == COUNT_ANGLE
    assert stored['reps'][0]['peak_angle_definition'] == HORIZONTAL_ANGLE
    assert max(p['left_lift'] for p in stored['samples']) == 65
    url = f'/api/history/{sid}'
    data = api.get(url).json()
    assert data['scoring_version'] == 'weighted-torso-v2'
    assert data['thresholds'] == result['thresholds']
    assert data['analysis']['angle_definition']['lift'] == COUNT_ANGLE
    assert data['quality_index'] == result['quality_index']
    assert data['training_volume_kg'] == 5
    rep, = data['reps']
    assert rep['status'] == 'correct' and rep['left']['lift'] == 90
    response = api.get(url+'/reps.csv')
    assert response.content.startswith(b'\xef\xbb\xbf')
    row, = csv.DictReader(io.StringIO(response.content.decode('utf-8-sig')))
    assert None not in row and None not in row.values()
    assert row['left_horizontal_abduction_deg'] == row['left_lift_deg'] == '90'
    assert row['count_angle_definition'] == COUNT_ANGLE
    assert row['peak_angle_definition'] == row['amplitude_definition'] == HORIZONTAL_ANGLE
    assert row['grade'] == rep['grade'] and float(row['rep_score']) == rep['rep_score']
    assert row['rep_number'] == row['rep'] == '1'
    assert float(row['elbow_min_deg']) == 135 and float(row['peak_max_deg']) == 110


def test_no_horizontal_plane(api):
    sid = save(workout(None))
    data = api.get(f'/api/history/{sid}').json()
    rep, = data['reps']
    assert rep['status'] == 'unreadable' and rep['left']['lift'] is None
    assert rep['peak_angle_definition'] == HORIZONTAL_ANGLE
    assert data['incorrect_reps'] == 0 and data['training_volume_kg'] == 5


def test_legacy_peak_unknown_and_snapshot_preserved(api):
    result = workout({'left': 90, 'right': 90})
    del result['reps'][0]['peak_angle_definition']
    result['thresholds']['elbow_min'] = 144
    sid = save(result)
    data = api.get(f'/api/history/{sid}').json()
    assert data['reps'][0]['peak_angle_definition'] == 'unknown'
    assert data['thresholds']['elbow_min'] == 144
    assert api.get('/api/thresholds').json()['elbow_min'] == 135


def test_csv_same_owner_required(api):
    sid = save(workout({'left': 90, 'right': 90}))
    url = f'/api/history/{sid}/reps.csv'
    api.post('/test-login/bob')
    assert api.get(url).status_code == 404
    api.cookies.clear()
    assert api.get(url).status_code == 401


def test_pre_profile_and_unversioned_history(api):
    result = workout({'left': 90, 'right': 90})
    del result['thresholds'], result['scoring_version'], result['reps'][0]['peak_angle_definition']
    result['target_lift'] = 70
    sid = save(result)
    detail = api.get(f'/api/history/{sid}').json()
    assert detail['thresholds'] == dict(elbow_min=150, elbow_max=170, lift_min=70)
    assert detail['reps'][0]['peak_angle_definition'] == COUNT_ANGLE
    del result['analysis_version'], result['count_angle_definition']
    sid = save(result)
    old = api.get(f'/api/history/{sid}').json()
    assert old['count_angle_definition'] == old['reps'][0]['peak_angle_definition'] == 'unknown'
    row, = csv.DictReader(io.StringIO(api.get(f'/api/history/{sid}/reps.csv').content.decode('utf-8-sig')))
    assert row['left_horizontal_abduction_deg'] == ''
    assert row['amplitude_definition'] == 'unknown'


def test_over_raise_grade_and_reason_export(api):
    sid = save(workout({'left': 130, 'right': 90}))
    url = f'/api/history/{sid}'
    rep, = api.get(url).json()['reps']
    assert rep['status'] == 'incorrect' and 'over_raise' in rep['errors']
    row, = csv.DictReader(io.StringIO(api.get(url+'/reps.csv').content.decode('utf-8-sig')))
    assert row['grade'] == rep['grade'] == '不合格'
    assert 'over_raise' in row['error_codes'] and '超過上限' in row['notes']
