"""Run the browser CSV functions on authenticated, isolated API responses."""
import csv
import io
import json
from pathlib import Path
import shutil
import subprocess

import pytest

from test_history_consistency import add, api  # shared disposable SQLite + session fixture

JS = Path(__file__).resolve().parents[1] / 'frontend/static/js/w8_analysis.js'
NODE = shutil.which('node')


def export(data, client=None):
    if not NODE:
        pytest.skip('Node.js is required for frontend exports')
    script = """
    const w=require(process.argv[1]), r=JSON.parse(require('fs').readFileSync(0,'utf8'));
    const s=w.normalize(r.analysis);
    process.stdout.write(JSON.stringify([w.summaryCSV(r),
        w.anglesCSV(s), w.waveletCSV(s)]));
    """
    output = subprocess.check_output([NODE, '-e', script, str(JS)], input=json.dumps(data).encode())
    files = json.loads(output)
    if client is not None:
        response = client.get(f"/api/history/{data['session_id']}/reps.csv")
        assert response.status_code == 200
        raw = response.content
    else:
        from backend.reports import reps_csv
        raw = reps_csv(data)
    files.insert(1, raw.decode('utf8'))
    for text in files:
        if text is not None:
            assert text.encode().startswith(b'\xef\xbb\xbf')
            assert 'NaN' not in text and 'Infinity' not in text
    return [list(csv.DictReader(io.StringIO(text[1:], newline=''))) if text else [] for text in files]


@pytest.mark.parametrize('weight,volume', [(0, 0), (2.5, 15), (None, None)])
def test_summary(api, weight, volume):
    sid = add('ciu', weight=weight)
    data = api.get(f'/api/history/{sid}').json()
    summary, reps, angles, _ = export(data, api)
    row, = summary
    for key in ('training_date', 'source', 'target_sets', 'target_reps', 'total_reps',
                'completed_sets', 'training_seconds', 'analysis_version'):
        assert row[key] == str(data[key])
    assert row['dumbbell_weight_kg'] == ('' if weight is None else str(weight))
    assert row['training_volume_kg'] == ('' if volume is None else str(volume))
    assert [row[k+'_reps'] for k in ('correct','incorrect','unreadable')] == ['1']*3
    assert row['accuracy_pct'] == '50'
    assert [r['status'] for r in reps] == ['correct','incorrect','unreadable']
    assert [r['error_codes'] for r in reps] == ['', 'low_raise', '']
    assert len(angles) == 128
    assert {r['joint'] for r in angles} == {'left_elbow','right_elbow','left_lift','right_lift'}
    for key in ('mean_angle_deg','std_angle_deg','min_angle_deg','max_angle_deg','rom_deg',
                'angle_cv_pct','mean_abs_angular_velocity_deg_s','max_abs_angular_velocity_deg_s'):
        assert angles[0][key] != ''
    assert angles[0]['velocity_deg_s'] == '' and angles[1]['velocity_deg_s'] == '0'


def test_rep_text():
    text = '手肘,"左側"\r\n角度不足'
    _, rows, _, _ = export(dict(reps=[dict(rep=2, set_number=1, notes=[text], status='incorrect',
                                          errors=['low_raise','elbow_too_bent'], start=0, peak=1, end=2)]))
    row, = rows
    assert row['notes'] == text
    assert row['error_codes'] == 'low_raise|elbow_too_bent'
    assert row['rep_number'] == '2' and row['set_number'] == '1'
    assert row['start_s'] == '0' and row['left_elbow_deg'] == ''


def test_wavelet(api):
    data = api.get(f'/api/history/{add()}').json()
    data['analysis']['series'] = data['analysis']['series'][2:3]
    data['analysis']['series'][0]['wavelet'] = dict(time_s=[0, .5], frequency_hz=[1,2],
                                                      power=[[None,0],[3.5,4]])
    *_, power = export(data, api)
    assert [(p['time_s'],p['frequency_hz'],p['power']) for p in power] == [
        ('0','1',''),('0.5','1','0'),('0','2','3.5'),('0.5','2','4')]
    assert power[0]['joint'] == 'left_lift'
    assert power[0]['angle_definition'] == 'shoulder_axis_outward_projection_asin'


def test_unknown_formula_and_no_wavelet(api):
    data = api.get(f'/api/history/{add(legacy=True)}').json()
    for s in data['analysis']['series']:
        s['wavelet'] = None
    summary, _, angles, wavelet = export(data, api)
    assert summary[0]['analysis_version'] == 'unknown'
    assert angles[-1]['joint'] == 'right_upper_arm_unknown'
    assert not wavelet


def test_no_details():
    summary, reps, angles, wavelet = export(dict(total_reps=1, reps=[]))
    assert not (reps or angles or wavelet)
    assert summary[0]['training_volume_kg'] == '' and summary[0]['accuracy_pct'] == ''


def test_other_owner_cannot_load_export(api):
    sid = add(owner='bob')
    assert api.get(f'/api/history/{sid}').status_code == 404
    api.cookies.clear()
    assert api.get(f'/api/history/{sid}').status_code == 401
