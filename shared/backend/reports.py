"""Authenticated training history. Store compact angle samples, never raw images."""
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3
from threading import RLock
from time import monotonic
from uuid import UUID
import zlib

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from database import workout_repository as repo
from database.home_stats import TAIPEI, get_home_stats
from database.user_progress import get_user_progress
from backend.features import features
from backend.training import Workout

router = APIRouter()
lock = RLock()
active = {}


class Plan(BaseModel):
    target_sets: int | None = Field(None, ge=1, le=10)
    target_reps: int | None = Field(None, ge=1, le=50)
    rest_seconds: int | None = Field(None, ge=0, le=300)
    dumbbell_weight_kg: float | None = Field(None, ge=0, le=100, multiple_of=.1)
    training_seconds: int | None = Field(None, ge=0, le=86400)


def user(request):
    uid = request.session.get('user_id')
    if not uid:
        raise HTTPException(401, '請先登入')
    return uid


def connect():
    db = sqlite3.connect(repo.DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('''CREATE TABLE IF NOT EXISTS training_details(
        session_id INTEGER PRIMARY KEY REFERENCES workout_sessions ON DELETE CASCADE,
        owner TEXT NOT NULL, token TEXT NOT NULL, source TEXT NOT NULL,
        plan TEXT NOT NULL, payload BLOB NOT NULL, UNIQUE(owner,token))''')
    return db


def save(uid, token, source, plan, result):
    when = datetime.now(TAIPEI).isoformat(timespec='seconds')
    counts = Counter(r['set_number'] for r in result['reps'])
    completed = (int(bool(counts)) if source=='video' else
                 sum(n >= (plan.target_reps or 1) for n in counts.values()))
    duration = plan.training_seconds if source=='live' else None
    duration = duration if duration is not None else round(result['duration'])
    blob = zlib.compress(json.dumps(result, allow_nan=False, separators=(',',':')).encode())
    with closing(connect()) as db, db:
        db.execute('BEGIN IMMEDIATE')
        old = db.execute('SELECT session_id FROM training_details WHERE owner=? AND token=?',
                         (uid,token)).fetchone()
        if old:
            return old[0]
        sid = db.execute('''INSERT INTO workout_sessions
            (user_id,started_at,completed_sets,total_reps,duration_seconds,error_count)
            VALUES(?,?,?,?,?,?)''', (uid,when,completed,result['total_reps'],duration,
                                     sum(len(r['errors']) for r in result['reps']))).lastrowid
        db.execute('INSERT INTO training_details VALUES(?,?,?,?,?,?)',
                   (sid,uid,token,source,plan.model_dump_json(),blob))
        for rep in result['reps']:
            rid = db.execute('''INSERT INTO exercise_reps(session_id,rep_number,is_correct,status)
                VALUES(?,?,?,?)''', (sid,rep['rep'],int(rep['status']=='correct'),rep['status'])).lastrowid
            db.executemany('''INSERT INTO exercise_errors(session_id,rep_id,occurred_at,error_type)
                VALUES(?,?,?,?)''', [(sid,rid,when,code) for code in rep['errors']])
    return sid


def live_frame(uid, token, group, part, data):
    with lock:
        now = monotonic()
        for key in list(active):
            if now-active[key][0]>3600:
                del active[key]
        key = (uid, token)
        if key not in active and len(active)>=32:
            raise HTTPException(429,'同時訓練數過多')
        workout = active.get(key,(None,None))[1] or Workout()
        if len(workout.samples)>=100000:
            raise HTTPException(413,'請先結束並儲存本次訓練')
        active[key] = (now,workout)
        measurement = data.pop('measurement',None)
        data['bilateral_ready'] = measurement is not None
        workout.feed(measurement,data['timestamp'],(group,part))
        data['reps'] = [r for r in workout.reps if r['set_number']==group]


@router.post('/api/live/{token}/finish')
def finish(token: UUID, plan: Plan, request: Request):
    uid = user(request)
    key = (uid,str(token))
    with lock:
        if key not in active:
            with closing(connect()) as db:
                old = db.execute('SELECT session_id FROM training_details WHERE owner=? AND token=?',key).fetchone()
            if old:
                return {'session_id':old[0]}
            raise HTTPException(409,'未收到有效訓練影格，請確認攝影機連線')
        workout = active[key][1]
        sid = save(uid,key[1],'live',plan,workout.result())
        del active[key]
        return {'session_id':sid}


def records(uid):
    progress = get_user_progress(uid, repo.DB_PATH)
    with closing(connect()) as db:
        meta = {r['session_id']:r for r in db.execute('''SELECT s.session_id,s.duration_seconds,
            d.plan,d.source FROM workout_sessions s LEFT JOIN training_details d USING(session_id)
            WHERE s.user_id=?''',(uid,))}
        errors = {}
        for e in db.execute('''SELECT e.session_id,e.error_type,count(*) AS n FROM exercise_errors e
            JOIN workout_sessions s USING(session_id) WHERE s.user_id=? GROUP BY e.session_id,e.error_type''',(uid,)):
            errors.setdefault(e[0],[]).append(dict(code=e[1],count=e[2]))
    for p in progress:
        sid = p['session_id']
        m = meta[sid]
        when = datetime.fromisoformat(p['started_at'].replace('Z','+00:00'))
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        p.update(json.loads(m['plan'] or '{}'))
        p.update(source=m['source'],training_seconds=round(m['duration_seconds']),
                 training_date=when.astimezone(TAIPEI).date().isoformat(),errors=errors.get(sid,[]))
    return sorted(progress,key=lambda p:(p['training_date'],p['session_id']))


@router.get('/api/history')
@router.get('/api/errors')
def history(request: Request):
    uid = user(request)
    rows = records(uid)
    stats = get_home_stats(uid,repo.DB_PATH)
    counts = Counter()
    for r in rows:
        counts.update({e['code']:e['count'] for e in r['errors']})
    stats.update(total_errors=sum(r['incorrect_reps'] for r in rows),error_types=len(counts),
                 recent_error_rate=rows[-1]['error_rate'] if rows else None)
    return dict(records=rows,stats=stats,categories=[dict(code=k,count=v) for k,v in counts.most_common()])


@router.get('/api/training/presets')
def presets(request: Request):
    rows = [r for r in records(user(request)) if r['source']=='live' and r['total_reps']]
    return dict(previous=rows[-1] if rows else None,
                best=max(rows,key=lambda r:(r['correct_reps'],r['accuracy'] or 0),default=None))


@router.get('/api/history/{sid}')
def detail(sid: int, request: Request):
    uid = user(request)
    with closing(connect()) as db:
        row = db.execute('''SELECT payload FROM training_details
            WHERE owner=? AND session_id=?''',(uid,sid)).fetchone()
    if not row:
        raise HTTPException(404,'沒有這筆分析紀錄')
    result = json.loads(zlib.decompress(row[0]))
    result['analysis'] = features(result.pop('samples'))
    result.update(next(r for r in records(uid) if r['session_id']==sid))
    result['quality'] = dict(correct=result['passed_reps'],incorrect=result['failed_reps'],
                             unreadable=result['unreadable_reps'])
    result['error_counts'] = {e['code']:e['count'] for e in result['errors']}
    return result
