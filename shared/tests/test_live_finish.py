"""Live finish contract with real Workout scoring and a private database."""
from contextlib import closing
from secrets import token_hex
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

root = Path(__file__).resolve().parents[2]
project = root if (root / 'opencv_mediapipe').is_dir() else root / 'reverse-fly-ai-coach'
sys.path.append(str(project))
from backend import reports
from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth


@pytest.fixture
def live(tmp_path, monkeypatch):
    path = tmp_path / 'live.db'
    monkeypatch.setattr(reports.repo, 'DB_PATH', path)
    monkeypatch.setattr(reports, 'active', {})
    init_database(path)
    migrate_user_auth(path)
    with closing(sqlite3.connect(path)) as db, db:
        db.executemany('INSERT INTO users(user_id) VALUES (?)', [('alice',), ('bob',)])

    from fastapi import FastAPI, Request
    from starlette.middleware.sessions import SessionMiddleware

    api = FastAPI()
    api.add_middleware(SessionMiddleware, secret_key=token_hex(32))
    api.include_router(reports.router)

    @api.post('/test-login/{uid}')
    def login(uid: str, request: Request):
        request.session['user_id'] = uid

    with TestClient(api) as client:
        client.post('/test-login/alice')
        yield client, str(uuid4()), path


def feed(token, kind, start=0, owner='alice'):
    levels = [5] * 10 + [80] * 12 + [5] * 10
    if kind == 'half':
        levels = levels[:22]
    for i, lift in enumerate(levels):
        row = {}
        for side in ('left', 'right'):
            row[side + '_lift'] = 5 if kind == 'idle' else lift
            row[side + '_elbow'] = 130 if kind == 'incorrect' else 160
            for joint in ('shoulder', 'elbow', 'wrist'):
                row[f'{side}_{joint}_visibility'] = .1 if kind == 'unreadable' and joint == 'wrist' else 1
        timestamp = start + i / 15 + (.6 if kind == 'gap' and i >= 17 else 0)
        reports.live_frame(owner, token, 1, 0, dict(
            timestamp=timestamp, measurement=None if kind == 'missing' else row))


def finish(client, token):
    return client.post(f'/api/live/{token}/finish', json={'target_reps': 1, 'dumbbell_weight_kg': 0})


def counts(path):
    with closing(sqlite3.connect(path)) as db:
        return tuple(db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
                     for table in ('workout_sessions', 'training_details', 'exercise_reps', 'exercise_errors'))


@pytest.mark.parametrize('kind,code', [
    (None, 'no_frames'), ('missing', 'no_valid_pose'),
    ('idle', 'no_completed_reps'), ('half', 'incomplete_motion'),
])
def test_no_session(live, kind, code):
    client, token, path = live
    if kind:
        feed(token, kind)
    response = finish(client, token)
    assert response.status_code == 409
    assert response.json()['code'] == code
    assert isinstance(response.json()['detail'], str)
    assert ('alice', token) not in reports.active
    assert finish(client, token).status_code == 409
    assert counts(path) == (0, 0, 0, 0)
    assert client.get('/api/history').json()['records'] == []


@pytest.mark.parametrize('kind,status', [
    ('correct', 'correct'), ('incorrect', 'incorrect'),
    ('unreadable', 'unreadable'), ('gap', 'unreadable'),
])
def test_completed(live, kind, status):
    client, token, path = live
    feed(token, kind)
    response = finish(client, token)
    assert response.status_code == 200
    sid = response.json()['session_id']
    report = client.get(f'/api/history/{sid}').json()
    assert report['total_reps'] == 1
    assert report['reps'][0]['status'] == status
    assert report['quality'][status] == 1
    assert counts(path) == (1, 1, 1, int(status == 'incorrect'))
    if status == 'unreadable':
        assert report['quality']['incorrect'] == 0
        assert report['pass_rate'] is None


def test_history_and_report(live):
    client, token, path = live
    for i, kind in enumerate(('correct', 'incorrect', 'unreadable')):
        feed(token, kind, start=i * 2.2)
    sid = finish(client, token).json()['session_id']
    report = client.get(f'/api/history/{sid}').json()
    assert report['quality'] == dict(correct=1, incorrect=1, unreadable=1)
    assert report['error_counts'] == {'elbow_too_bent': 1}
    assert report['analysis']['series']
    history = client.get('/api/history').json()['records']
    assert len(history) == 1
    assert history[0]['total_reps'] == 3
    assert history[0]['accuracy'] == 50
    assert history[0]['dumbbell_weight_kg'] == 0
    assert client.get('/api/errors').json()['categories'] == [dict(code='elbow_too_bent', count=1)]
    assert counts(path) == (1, 1, 3, 1)


def test_owner_and_session(live):
    client, token, path = live
    feed(token, 'correct')
    client.cookies.clear()
    assert finish(client, token).status_code == 401
    client.post('/test-login/bob')
    assert finish(client, token).status_code == 409
    feed(token, 'incorrect', owner='bob')
    bob = finish(client, token).json()['session_id']
    client.post('/test-login/alice')
    assert client.get(f'/api/history/{bob}').status_code == 404
    assert client.get('/api/history').json()['records'] == []
    assert finish(client, token).json()['session_id'] != bob
    assert counts(path) == (2, 2, 2, 1)


def test_retry_and_late_frames(live):
    client, token, path = live
    feed(token, 'correct')
    saved = finish(client, token).json()
    assert finish(client, token).json() == saved
    feed(token, 'missing')
    assert finish(client, token).json() == saved
    feed(token, 'incorrect')
    assert finish(client, token).json() == saved
    assert counts(path) == (1, 1, 1, 0)
