"""History and menu contracts against disposable user-owned SQLite rows."""
from contextlib import closing
from secrets import token_hex
import json
from pathlib import Path
import sys
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
import numpy as np
import pytest
from starlette.middleware.sessions import SessionMiddleware

root = Path(__file__).resolve().parents[2]
sys.path.append(str(root if (root/'opencv_mediapipe').is_dir() else root/'reverse-fly-ai-coach'))
from backend import reports
from backend.features import features
from backend.training import Workout
from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth


@pytest.fixture
def api(tmp_path, monkeypatch):
    path = tmp_path / 'history.db'
    monkeypatch.setattr(reports.repo, 'DB_PATH', path)
    init_database(path)
    migrate_user_auth(path)
    with closing(reports.connect()) as db, db:
        db.executemany('INSERT INTO users(user_id) VALUES (?)', [('alice',), ('bob',)])
    app = FastAPI()
    app.add_middleware(SessionMiddleware, secret_key=token_hex(32))
    app.include_router(reports.router)

    @app.post('/test-login/{name}')
    def login(name: str, request: Request):
        request.session['user_id'] = name

    with TestClient(app) as client:
        client.post('/test-login/alice')
        yield client


def add(statuses='c', *, weight=None, source='live', owner='alice',
        date='2026-01-01T12:00:00+08:00', legacy=False, **fields):
    plan = reports.Plan(target_sets=2, target_reps=3, rest_seconds=0, dumbbell_weight_kg=weight)
    w = Workout()
    reps = []
    for i, code in enumerate(statuses, 1):
        reps.append(dict(rep=i, set_number=1, status=dict(c='correct', i='incorrect', u='unreadable')[code],
                           errors=['low_raise'] if code == 'i' else []))
    w.samples = [dict(t=i/15, segment=1, left_elbow=160, right_elbow=160,
                      left_lift=60, right_lift=55) for i in range(32)]
    w.readable = 32
    # Historical fixtures intentionally omit quality components. Build the
    # envelope first, then supply their stored counters without re-scoring.
    result = w.result()
    judged = len(reps) - statuses.count("u")
    result.update(reps=reps, total_reps=len(reps), passed_reps=statuses.count('c'),
                  failed_reps=statuses.count('i'), unreadable_reps=statuses.count('u'),
                  scored_reps=judged, pass_rate=round(100*statuses.count('c')/judged, 1) if judged else None)
    params = plan.model_dump()
    if legacy:
        for key in ('analysis_version', 'count_angle_definition', 'scoring_version', 'thresholds'):
            result.pop(key)
        params.pop('dumbbell_weight_kg')
    sid = reports.save(owner, str(uuid4()), source, plan, result)
    params.update(fields)
    with closing(reports.connect()) as db, db:
        db.execute('UPDATE workout_sessions SET started_at=? WHERE session_id=?', (date, sid))
        db.execute('UPDATE training_details SET plan=? WHERE session_id=?', (json.dumps(params), sid))
    return sid


def presets(api):
    return api.get('/api/training/presets').json()


@pytest.mark.parametrize('invalid', [
    dict(target_sets=None), dict(target_reps=None), dict(rest_seconds=None),
    dict(target_sets=11), dict(target_reps=0), dict(rest_seconds=301),
    dict(rest_seconds=-1), dict(target_sets=True), dict(target_reps=1.5),
    dict(source='video'), dict(statuses=''),
])
def test_menu_requires_complete_live_plan(api, invalid):
    add(**invalid)
    assert presets(api) == {'previous': None, 'best': None}


def test_previous_and_unreadable(api):
    sid = add('uuu')
    menus = presets(api)
    assert menus['previous']['session_id'] == sid
    assert menus['previous']['rest_seconds'] == 0
    assert menus['best'] is None
    judged = add('i')
    add('uuu')
    add('ccc', target_sets=None)
    assert presets(api)['best']['session_id'] == judged
    assert presets(api)['previous']['unreadable_reps'] == 3


def test_ranking(api):
    add('c', weight=100)
    primary = add('ccii', weight=0)
    assert presets(api)['best']['session_id'] == primary
    secondary = add('ccu')
    assert presets(api)['best']['session_id'] == secondary
    latest = add('cc', date='2026-01-02T05:00:00Z')
    add('cc', date='2026-01-02T12:00:00+08:00')
    assert [row['session_id'] for row in presets(api).values()] == [latest, latest]


@pytest.mark.parametrize('weight,volume', [(0, 0), (2.5, 15), (None, None), (0.1, 0.6)])
def test_volume_across_endpoints(api, weight, volume):
    sid = add('ciu', weight=weight)
    detail = api.get(f'/api/history/{sid}').json()
    assert detail['quality'] == dict(correct=1, incorrect=1, unreadable=1)
    for row in [detail, *presets(api).values(),
                api.get('/api/history').json()['records'][0],
                api.get('/api/errors').json()['records'][0]]:
        assert row['dumbbell_weight_kg'] == weight
        assert row['training_volume_kg'] == volume
        assert row['total_reps'] == 3
        assert row['accuracy'] == 50


def test_legacy_and_current(api):
    legacy = add(legacy=True)
    old = api.get(f'/api/history/{legacy}').json()
    assert old['training_volume_kg'] is old['dumbbell_weight_kg'] is None
    assert old['analysis']['analysis_version'] == 'unknown'
    assert old['analysis']['series'][2]['angle_definition'] == 'unknown'
    assert old['analysis']['series'][2]['statistics']['mean_angle_deg'] == 60
    new = api.get(f'/api/history/{add()}').json()
    a = new['analysis']
    assert a['analysis_version'] == new['analysis_version'] == 'shoulder-axis-lift-v1'
    assert a['schema_version'] == 1 and a['coordinate_system'] == '3d'
    lift = a['series'][2]
    assert lift['source_key'] == 'left_lift' and lift['angle_unit'] == 'deg'
    assert lift['joint'] == 'left_arm_raise' and lift['compatibility_alias']
    assert lift['angle_definition'] == 'shoulder_axis_outward_projection_asin'


def test_isolation(api):
    sid = add('ccc', owner='bob')
    for url in ('/api/errors', '/api/history'):
        assert api.get(url).json()['records'] == []
    assert api.get(f'/api/history/{sid}').status_code == 404
    assert presets(api) == dict(previous=None, best=None)


def test_signal_math():
    t = np.arange(301) / 30
    x = 50 + 10*np.sin(2*np.pi*t)
    rows = [dict(t=a, segment=1, left_lift=b) for a, b in zip(t, x)]
    old = features(rows)['series'][0]
    new = features(rows, 'shoulder-axis-lift-v1')['series'][0]
    for key in ('statistics', 'samples', 'wavelet'):
        assert old[key] == new[key]
    stats = new['statistics']
    assert stats['std_angle_deg'] == pytest.approx(np.std(x))
    assert stats['rom_deg'] == pytest.approx(np.ptp(x))
    assert stats['angle_cv_pct'] == pytest.approx(100*np.std(x)/np.mean(x))
    assert new['samples'][1]['velocity_deg_s'] == pytest.approx((x[1]-x[0])*30)
    w = new['wavelet']
    peak = np.argmax(np.nansum(np.array(w['power'], float), axis=1))
    assert w['frequency_hz'][peak] == pytest.approx(1, abs=.1)


def test_summary_before_training_details(api):
    sid = add('ciu')
    with closing(reports.connect()) as db, db:
        db.execute('DELETE FROM training_details WHERE session_id=?', (sid,))
    data = api.get(f'/api/history/{sid}').json()
    assert data['quality'] == dict(correct=1, incorrect=1, unreadable=1)
    assert data['analysis_version'] == 'unknown'
    assert data['analysis']['series'] == [] and data['reps'] == []
    assert data['training_volume_kg'] is data['dumbbell_weight_kg'] is None
    assert presets(api) == dict(previous=None, best=None)
    api.post('/test-login/bob')
    assert api.get(f'/api/history/{sid}').status_code == 404


def test_unversioned_arm_raise():
    series = features([dict(t=0, segment=1, left_arm_raise=95)])['series']
    assert len(series) == 1
    assert series[0]['source_key'] == 'left_arm_raise'
    assert series[0]['angle_definition'] == 'unknown'
    assert series[0]['samples'][0]['angle_deg'] == 95
