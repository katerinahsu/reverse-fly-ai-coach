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
import os

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from database import workout_repository as repo
from database.home_stats import TAIPEI, get_home_stats
from database.user_progress import get_user_progress
from backend.features import features, ANALYSIS_VERSION, COUNT_ANGLE, HORIZONTAL_ANGLE
from thresholds import snapshot
from backend.training import Workout
from backend.analysis import ATTEMPT_RISE
from fastapi.responses import JSONResponse

router = APIRouter()
lock = RLock()
active = {}
IS_RENDER = os.getenv("RENDER") == "true"

MAX_ACTIVE_WORKOUTS = 4 if IS_RENDER else 32
MAX_WORKOUT_SAMPLES = 6000 if IS_RENDER else 100000
WORKOUT_IDLE_TIMEOUT = 600 if IS_RENDER else 3600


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


def has_motion(result):
    if not result.get("reference_axis"):
        return False
    from backend.replay import motion
    return bool(motion(result)["clips"])


def save(uid, token, source, plan, result):
    when = datetime.now(TAIPEI).isoformat(timespec='seconds')
    counts = Counter(r['set_number'] for r in result['reps'])
    completed = (int(bool(counts)) if source=='video' else
                 sum(n >= (plan.target_reps or 1) for n in counts.values()))
    duration = plan.training_seconds if source=='live' else None
    duration = duration if duration is not None else round(result['duration'])
    result["has_motion"] = has_motion(result)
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
                   (sid,uid,token,source,json.dumps({**plan.model_dump(mode="json"), "has_motion":result["has_motion"]}),blob))
        for rep in result['reps']:
            rid = db.execute('''INSERT INTO exercise_reps(session_id,rep_number,is_correct,status)
                VALUES(?,?,?,?)''', (sid,rep['rep'],int(rep['status']=='correct'),rep['status'])).lastrowid
            db.executemany('''INSERT INTO exercise_errors(session_id,rep_id,occurred_at,error_type)
                VALUES(?,?,?,?)''', [(sid,rid,when,code) for code in rep['errors']])
    return sid


def live_frame(uid, token, group, part, data, calibrating=False, target_reps=None):
    with lock:
        now = monotonic()
        for key in list(active):
            if now-active[key][0]>WORKOUT_IDLE_TIMEOUT:
                del active[key]
        key = (uid, token)
        if key not in active and len(active)>=MAX_ACTIVE_WORKOUTS:
            raise HTTPException(429,'同時訓練數過多')
        workout = active.get(key,(None,None))[1] or Workout()
        if len(workout.samples)>=MAX_WORKOUT_SAMPLES:
            raise HTTPException(413,'請先結束並儲存本次訓練')
        active[key] = (now,workout)
        measurement = data.pop('measurement',None)
        data['bilateral_ready'] = measurement is not None
        if calibrating:
            if workout.calibration_group != group:
                from backend.quality import TorsoCalibration
                workout.calibration = TorsoCalibration()
                workout.calibration_group = group
            workout.calibration.add(measurement,data["timestamp"])
            data.update(torso_ready=workout.calibration.ready, calibration_set=group)
            return
        remaining = None if target_reps is None else target_reps - sum(
            r['set_number'] == group for r in workout.reps)
        if remaining is None:
            workout.feed(measurement,data['timestamp'],(group,part))
        elif remaining > 0:
            workout.feed(measurement,data['timestamp'],(group,part),max_reps=remaining)
        data['reps'] = [r for r in workout.reps if r['set_number']==group]


def release_calibration(uid, token):
    """Free a stopped countdown without discarding any training samples."""
    with lock:
        key = (uid, token)
        entry = active.get(key)
        if entry and not entry[1].samples and not entry[1].reps:
            del active[key]


def unfinished_reason(workout):
    """Only classify missing completions. Never re-score a completed rep."""
    if workout is None or not workout.samples:
        return 'no_frames', '未收到訓練影格，請確認攝影機連線'
    if not workout.readable:
        return 'no_valid_pose', '沒有有效骨架，請調整攝影機位置後重新訓練'
    if not workout.reps:
        # Reuse the counter's observed range in the current section.
        if workout.high - workout.low >= ATTEMPT_RISE:
            return 'incomplete_motion', '偵測到動作幅度，但沒有完成一次動作，未儲存'
        return 'no_completed_reps', '未偵測到達起動幅度的完整動作，未儲存'
    return None


@router.post('/api/live/{token}/finish')
def finish(token: UUID, plan: Plan, request: Request):
    uid = user(request)
    key = (uid, str(token))
    with lock:
        workout = active[key][1] if key in active else None
        reason = unfinished_reason(workout)
        if reason:
            # A late frame can recreate active state after a successful finish.
            with closing(connect()) as db:
                old = db.execute('SELECT session_id FROM training_details WHERE owner=? AND token=?', key).fetchone()
            active.pop(key, None)
            if old:
                return {'session_id': old[0]}
            code, detail = reason
            return JSONResponse(status_code=409, content={'code': code, 'detail': detail})

        sid = save(uid, key[1], 'live', plan, workout.result())
        del active[key]
        return {'session_id': sid}


def started_at(record):
    when = datetime.fromisoformat(record['started_at'].replace('Z', '+00:00'))
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.astimezone(TAIPEI)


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
        when = started_at(p)
        plan = json.loads(m['plan'] or '{}') or {}
        for field in ('target_sets', 'target_reps', 'rest_seconds', 'dumbbell_weight_kg'):
            p[field] = plan.get(field)
        p['has_motion'] = plan.get('has_motion') is True
        weight = p['dumbbell_weight_kg']
        if type(weight) not in (int, float) or not 0 <= weight <= 100:
            weight = p['dumbbell_weight_kg'] = None
        # Plan weights have 0.1 kg precision. Include every completed rep.
        p['training_volume_kg'] = None if weight is None else round(weight * 2 * p['total_reps'], 1)
        p.update(source=m['source'],training_seconds=round(m['duration_seconds']),
                 training_date=when.date().isoformat(),errors=errors.get(sid,[]))
    return sorted(progress, key=lambda p: (started_at(p), p['session_id']))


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


def reusable_menu(row):
    if row['source'] != 'live' or row['total_reps'] <= 0:
        return False
    fields = ('target_sets', 'target_reps', 'rest_seconds')
    if any(row[field] is None for field in fields):
        return False
    try:
        Plan.model_validate({field: row[field] for field in fields}, strict=True)
    except ValueError:
        return False
    return True


@router.get('/api/training/presets')
def presets(request: Request):
    rows = [r for r in records(user(request)) if reusable_menu(r)]
    judged = (r for r in rows if r['accuracy'] is not None)
    best = max(judged, default=None, key=lambda r: (
        r['correct_reps'], r['accuracy'], started_at(r), r['session_id']))
    return dict(previous=rows[-1] if rows else None, best=best)


@router.get('/api/thresholds')
def current_thresholds():
    return snapshot()


@router.get('/api/history/{sid}')
def detail(sid: int, request: Request):
    result = stored_session(sid, request, allow_summary=True)
    return history_detail(sid, request, result)


@router.get("/api/history/{sid}/motion")
def replay_session(sid: int, request: Request):
    from backend.replay import motion
    from fastapi.responses import JSONResponse
    payload = motion(stored_session(sid,request))
    return JSONResponse(payload, headers={"Cache-Control":"private, no-store"})


def stored_session(sid, request, allow_summary=False):
    uid = user(request)
    with closing(connect()) as db:
        row = db.execute('''SELECT payload FROM training_details
            WHERE owner=? AND session_id=?''',(uid,sid)).fetchone()
    if not row:
        if allow_summary and any(r['session_id']==sid and r['source'] is None for r in records(uid)):
            return {'reps': []}
        raise HTTPException(404,'沒有這筆分析紀錄')
    return json.loads(zlib.decompress(row[0]))


def history_detail(sid,request,result):
    uid = user(request)
    if "has_motion" not in result:
        result["has_motion"] = has_motion(result)
    summary = next((r for r in records(uid) if r['session_id'] == sid), None)
    if summary is None:
        raise HTTPException(404, '沒有這筆分析紀錄')
    # Only pre-profile results with a saved target have historical criteria.
    if 'thresholds' not in result and result.get('target_lift') is not None and not result.get('scoring_version'):
        result['thresholds'] = dict(elbow_min=150, elbow_max=170, lift_min=result['target_lift'])
    result['analysis_version'] = result.get('analysis_version') or 'unknown'
    result['analysis'] = features(result.pop('samples', []), result['analysis_version'])
    result['count_angle_definition'] = result['analysis']['angle_definition']['lift']
    # A scoring version alone cannot prove that a legacy peak had a torso plane.
    legacy_axis = result['analysis_version'] == ANALYSIS_VERSION and not result.get('scoring_version')
    for rep in result.get('reps', []):
        rep.setdefault('peak_angle_definition', COUNT_ANGLE if legacy_axis else 'unknown')
    summary.pop("has_motion", None)  # Older payloads may have joints but no plan flag.
    result.update(summary)
    result['passed_reps'] = summary['correct_reps']
    result['failed_reps'] = summary['incorrect_reps']
    result['quality'] = dict(correct=summary['correct_reps'], incorrect=summary['incorrect_reps'],
                             unreadable=summary['unreadable_reps'])
    result['error_counts'] = {e['code']:e['count'] for e in result['errors']}
    return result


def reps_csv(data):
    """Single export contract for the history endpoint and the report button."""
    import csv
    import io
    from math import isfinite

    def cell(value):
        if isinstance(value, float) and not isfinite(value):
            return None
        if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')):
            return "'" + value
        return value

    stream = io.StringIO(newline='')
    writer = csv.writer(stream)
    # Preserve the original API order and append explicit units/definitions.
    writer.writerow([
        'set', 'rep', 'peak_s', 'status', 'left_elbow_deg', 'left_grade',
        'right_elbow_deg', 'right_grade', 'left_lift_deg', 'right_lift_deg',
        'symmetry_deg', 'torso_deg', 'mean_speed_deg_s', 'elbow_control',
        'workout_quality', 'weight_coverage_pct', 'grade', 'left_lift_grade',
        'right_lift_grade', 'hinge_deg', 'pause_s', 'lowering_s', 'pass_rate',
        'ideal_rate', 'rep_score', 'torso_grade', 'torso_mode', 'torso_calibration_s',
        'torso_warning_s', 'torso_over_s', 'rep_number', 'set_number', 'error_codes',
        'notes', 'start_s', 'end_s', 'tracking_lost', 'left_amplitude_deg',
        'right_amplitude_deg', 'analysis_version', 'amplitude_definition',
        'scoring_version', 'count_angle_definition', 'peak_angle_definition',
        'left_horizontal_abduction_deg', 'right_horizontal_abduction_deg',
        'elbow_min_deg', 'elbow_max_deg', 'peak_min_deg', 'peak_max_deg',
    ])
    q = data.get('quality_index') or {}
    rules = data.get('thresholds') or {}
    for r in data.get('reps', []):
        left, right = r.get('left') or {}, r.get('right') or {}
        definition = r.get('peak_angle_definition', 'unknown')
        horizontal = definition == HORIZONTAL_ANGLE
        row = [
            r.get('set_number'), r.get('rep'), r.get('peak'), r.get('status'),
            left.get('elbow'), left.get('grade'), right.get('elbow'), right.get('grade'),
            left.get('lift'), right.get('lift'), r.get('symmetry'), r.get('torso'),
            r.get('speed'), r.get('elbow_control'), q.get('score'), q.get('coverage'),
            r.get('grade'), left.get('lift_grade'), right.get('lift_grade'),
            r.get('hinge'), r.get('pause'), r.get('lowering'), data.get('pass_rate'),
            data.get('ideal_rate'), r.get('rep_score'), r.get('torso_grade'),
            r.get('torso_mode'), r.get('torso_calibration_s'), r.get('torso_warning_s'),
            r.get('torso_over_s'), r.get('rep'), r.get('set_number'),
            '|'.join(r.get('errors') or []), '\n'.join(r.get('notes') or []),
            r.get('start'), r.get('end'), r.get('tracking_lost'), left.get('lift'),
            right.get('lift'), data.get('analysis_version', 'unknown'), definition,
            data.get('scoring_version', 'unknown'), data.get('count_angle_definition', 'unknown'),
            definition, left.get('lift') if horizontal else None,
            right.get('lift') if horizontal else None, rules.get('elbow_min'),
            rules.get('elbow_max'), rules.get('lift_min'),
            rules.get('rules', {}).get('upper_arm', {}).get('max'),
        ]
        writer.writerow(map(cell, row))
    return stream.getvalue().encode('utf-8-sig')


@router.get('/api/history/{sid}/reps.csv')
def export_reps(sid: int, request: Request):
    from fastapi.responses import Response
    return Response(reps_csv(detail(sid, request)), media_type='text/csv',
                    headers={'Content-Disposition': f'attachment; filename="reps-{sid}.csv"'})
