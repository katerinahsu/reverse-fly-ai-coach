"""Exercise the actual FastAPI video dispatch with a synthetic Flask response."""
from contextlib import closing
from secrets import token_hex
from pathlib import Path
import runpy
import sqlite3
import sys
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
import pytest
from starlette.middleware.sessions import SessionMiddleware

root = Path(__file__).resolve().parents[2]
project = root if (root / 'opencv_mediapipe').is_dir() else root / 'reverse-fly-ai-coach'
sys.path.append(str(project))
from backend import reports
from backend.training import Workout, recording
from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth


def analysis(kind):
    workout = Workout()
    for i, angle in enumerate([5]*10 + [80]*12 + [5]*10):
        row = {}
        for side in ('left', 'right'):
            row[side + '_lift'] = 5 if kind == 'idle' else angle
            row[side + '_elbow'] = 130 if kind == 'incorrect' else 160
            for joint in ('shoulder', 'elbow', 'wrist'):
                row[f'{side}_{joint}_visibility'] = .1 if kind == 'unreadable' and joint == 'wrist' else 1
        workout.feed(None if kind == 'missing' else row, i/15)
    return workout.result()


@pytest.fixture
def video(tmp_path, monkeypatch):
    path = tmp_path / 'video.db'
    monkeypatch.setattr(reports.repo, 'DB_PATH', path)
    init_database(path)
    migrate_user_auth(path)
    with closing(reports.connect()) as db, db:
        db.executemany('INSERT INTO users(user_id) VALUES (?)', [('alice',), ('bob',)])

    api = FastAPI()
    api.add_middleware(SessionMiddleware, secret_key=token_hex(32))

    @api.post('/test-login/{uid}')
    def login(uid: str, request: Request):
        request.session['user_id'] = uid

    bridge = Mock()
    response = bridge.return_value.open.return_value
    response.status_code = 200
    vision = SimpleNamespace(config={}, add_url_rule=Mock())
    # Mount production routes on a disposable app without importing Flask or starting a camera.
    with monkeypatch.context() as modules:
        for name, attrs in {
            'backend.main': dict(app=api), 'web_app': dict(app=vision),
            'backend.api': dict(upload_video=Mock()), 'werkzeug.test': dict(Client=bridge),
        }.items():
            modules.setitem(sys.modules, name, SimpleNamespace(**attrs))
        runpy.run_path(str(Path(__file__).resolve().parents[1] / 'integration_app.py'))
    assert vision.config['RECORDING_ANALYZER'] is recording
    spy = Mock(wraps=reports.save)
    monkeypatch.setattr(reports, 'save', spy)
    with TestClient(api) as client:
        client.post('/test-login/alice')
        token = str(uuid4())

        def post(query='', kind='correct', upload=token):
            response.get_json.side_effect = lambda: analysis(kind)
            return client.post('/api/analyze-video' + query, headers={'X-Upload-ID': upload},
                               files={'video': ('sample.mov', b'synthetic')})

        yield SimpleNamespace(client=client, post=post, spy=spy, bridge=bridge, path=path)


def counts(v):
    with closing(sqlite3.connect(v.path)) as db:
        return tuple(db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
                     for table in ('workout_sessions', 'training_details', 'exercise_reps', 'exercise_errors'))


@pytest.mark.parametrize('query', ['?save=false', '', '?save=false&session_id=99&user_id=bob'])
def test_preview(video, query):
    response = video.post(query, 'incorrect')
    assert response.status_code == 200
    data = response.json()
    assert data['saved'] is False and data['session_id'] is None
    assert data['total_reps'] == data['failed_reps'] == 1
    assert 'samples' not in data
    video.spy.assert_not_called()
    assert counts(video) == (0, 0, 0, 0)


@pytest.mark.parametrize('query', ['?save=1', '?save=', '?save=yes', '?save=false&save=true'])
def test_invalid(video, query):
    assert video.post(query).status_code == 422
    video.bridge.assert_not_called()
    assert counts(video) == (0, 0, 0, 0)


@pytest.mark.parametrize('kind', ['missing', 'idle'])
def test_empty(video, kind):
    data = video.post('?save=true', kind).json()
    assert data['total_reps'] == 0
    assert data['readable_frames'] == (0 if kind == 'missing' else 32)
    assert data['saved'] is False and data['session_id'] is None
    video.spy.assert_not_called()
    assert counts(video) == (0, 0, 0, 0)


@pytest.mark.parametrize('kind', ['correct', 'incorrect', 'unreadable'])
def test_save(video, kind):
    res = video.post('?save=true&dumbbell_weight_kg=0', kind)
    assert res.status_code == 200
    data = res.json()
    assert data['saved'] is True and data['session_id'] > 0
    detail = video.client.get('/api/history/' + str(data['session_id'])).json()
    assert detail['source'] == 'video' and detail['quality'][kind] == 1
    assert detail['dumbbell_weight_kg'] == 0
    assert counts(video) == (1, 1, 1, int(kind == 'incorrect'))


def test_retry_and_preview(video):
    assert video.post('?save=false').json()['saved'] is False
    first = video.post('?save=true').json()
    assert video.post('?save=true').json()['session_id'] == first['session_id']
    video.spy.reset_mock()
    preview = video.post('?save=false').json()
    assert preview['saved'] is False and preview['session_id'] is None
    video.spy.assert_not_called()
    assert counts(video) == (1, 1, 1, 0)


def test_session_isolation(video):
    alice = video.post('?save=true').json()['session_id']
    url = f'/api/history/{alice}'
    video.client.cookies.clear()
    video.bridge.reset_mock()
    assert video.post('?save=true').status_code == 401
    assert video.client.get(url).status_code == 401
    video.bridge.assert_not_called()
    video.client.post('/test-login/bob')
    assert video.client.get(url).status_code == 404
    bob = video.post(f'?save=true&session_id={alice}&user_id=alice', 'incorrect').json()
    assert bob['saved'] and bob['session_id'] != alice
    assert video.client.get(url).status_code == 404
    video.client.post('/test-login/alice')
    assert video.client.get(url).json()['quality']['correct'] == 1
    assert counts(video) == (2, 2, 2, 1)


def test_bad_token(video):
    assert video.post('?save=true', upload='invalid').status_code == 422
    video.bridge.assert_not_called()
    assert counts(video) == (0, 0, 0, 0)
