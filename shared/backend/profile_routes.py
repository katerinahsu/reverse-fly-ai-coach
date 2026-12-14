"""Authenticated profile endpoints for the integration app."""
import json
import re
import sqlite3
from contextlib import closing

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from database.user_auth import _database_path, _hash_password, _verify_password

router = APIRouter(prefix="/my/profile", tags=["profile"])


def _uid(request):
    uid = request.session.get("user_id")
    if not uid:
        raise HTTPException(401, "請先登入帳號")
    return uid


def _result(data):
    return JSONResponse(data, headers={"Cache-Control": "no-store"})


def _connect():
    conn = sqlite3.connect(_database_path(None), timeout=10)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _get_profile(uid):
    with closing(_connect()) as conn:
        user = conn.execute("SELECT username FROM users WHERE user_id = ?", (uid,)).fetchone()
        if not user or not user[0]:
            raise HTTPException(401, "帳號不存在，請重新登入")
        exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='user_profiles'").fetchone()
        row = conn.execute("SELECT display_name FROM user_profiles WHERE user_id = ?", (uid,)).fetchone() if exists else None
        return {"user_id": uid, "username": user[0], "display_name": row[0] if row else user[0]}


def _set_name(uid, name):
    with closing(_connect()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        user = conn.execute("SELECT username FROM users WHERE user_id = ?", (uid,)).fetchone()
        if not user or not user[0]:
            raise HTTPException(401, "帳號不存在，請重新登入")
        conn.execute("""CREATE TABLE IF NOT EXISTS user_profiles (
            user_id TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
            display_name TEXT NOT NULL
        )""")
        conn.execute("""INSERT INTO user_profiles(user_id, display_name) VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET display_name=excluded.display_name""", (uid, name))
        return {"user_id": uid, "username": user[0], "display_name": name}


def _change_password(uid, current, new):
    with closing(_connect()) as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE user_id = ?", (uid,)).fetchone()
        if not row or not row[0]:
            raise HTTPException(401, "帳號不存在，請重新登入")
        if not _verify_password(current, row[0]):
            raise HTTPException(400, "目前密碼不正確")
        if current == new:
            raise HTTPException(400, "新密碼不能與目前密碼相同")
        new_hash = _hash_password(new)
        with conn:
            changed = conn.execute("UPDATE users SET password_hash = ? WHERE user_id = ? AND password_hash = ?", (new_hash, uid, row[0])).rowcount
            if changed != 1:
                raise HTTPException(409, "帳號資料已變更，請重新確認")


async def _body(request):
    # JSON + non-simple custom header prevents cross-origin form submissions.
    origin = request.headers.get("origin")
    expected = f"{request.url.scheme}://{request.url.netloc}"
    if (request.headers.get("x-profile-request") != "1" or
        (origin is not None and origin != expected) or
        request.headers.get("sec-fetch-site") == "cross-site"):
        raise HTTPException(403, "不允許跨站修改帳號資料")
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(415, "請使用 JSON 格式")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > 16384:
            raise HTTPException(413, "輸入資料過大")
        data.extend(chunk)
    try:
        result = json.loads(data)
    except (ValueError, UnicodeError):
        raise HTTPException(400, "輸入格式錯誤") from None
    if not isinstance(result, dict):
        raise HTTPException(400, "輸入格式錯誤")
    return result


@router.get("")
def get_profile(request: Request):
    return _result(_get_profile(_uid(request)))


@router.patch("/name")
async def set_name(request: Request):
    uid = _uid(request)
    data = await _body(request)
    name = data.get("display_name")
    if not isinstance(name, str):
        raise HTTPException(400, "請輸入顯示名稱")
    name = name.strip()
    if not 1 <= len(name) <= 40 or not name.isprintable():
        raise HTTPException(400, "顯示名稱須為 1～40 個可顯示字元")
    return _result(await run_in_threadpool(_set_name, uid, name))


@router.post("/password")
async def change_password(request: Request):
    uid = _uid(request)
    data = await _body(request)
    current, new = data.get("current_password"), data.get("new_password")
    if not isinstance(current, str) or not 1 <= len(current) <= 1024:
        raise HTTPException(400, "請輸入目前密碼")
    if not isinstance(new, str) or not 12 <= len(new) <= 1024:
        raise HTTPException(400, "新密碼長度須為 12～1024 個字元")
    try:
        current.encode('utf-8'); new.encode('utf-8')
    except UnicodeError:
        raise HTTPException(400, "密碼含無效字元") from None
    await run_in_threadpool(_change_password, uid, current, new)
    request.session.clear()
    return _result({"message": "密碼修改成功，請使用新密碼重新登入"})


# Identity changes keep the permanent user_id and all workout foreign keys.
def _set_identity(uid, username, name, current):
    with closing(_connect()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        user = conn.execute("SELECT username, password_hash FROM users WHERE user_id = ?", (uid,)).fetchone()
        if not user or not user[0]:
            raise HTTPException(401, "帳號不存在，請重新登入")
        changed = username != user[0]
        if changed:
            if not isinstance(current, str) or not 1 <= len(current) <= 1024:
                raise HTTPException(400, "請輸入目前密碼")
            if not _verify_password(current, user[1]):
                raise HTTPException(400, "目前密碼不正確")
            if conn.execute("SELECT 1 FROM users WHERE username = ? AND user_id != ?", (username, uid)).fetchone():
                raise HTTPException(409, "此帳號已被註冊")
            try:
                conn.execute("UPDATE users SET username = ? WHERE user_id = ?", (username, uid))
            except sqlite3.IntegrityError:
                raise HTTPException(409, "此帳號已被註冊") from None
        conn.execute("""CREATE TABLE IF NOT EXISTS user_profiles (
            user_id TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
            display_name TEXT NOT NULL
        )""")
        conn.execute("""INSERT INTO user_profiles(user_id, display_name) VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET display_name=excluded.display_name""", (uid, name))
        return {"user_id": uid, "username": username, "display_name": name, "relogin_required": changed}


@router.patch("/identity")
async def set_identity(request: Request):
    uid = _uid(request)
    data = await _body(request)
    username, name, current = data.get("username"), data.get("display_name"), data.get("current_password")
    if not isinstance(username, str) or not re.fullmatch(r"[a-z0-9_]{4,30}", username):
        raise HTTPException(400, "帳號須為 4～30 個英文字母、數字或底線")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 40 or not name.strip().isprintable():
        raise HTTPException(400, "顯示名稱須為 1～40 個可顯示字元")
    if isinstance(current, str):
        try:
            current.encode('utf-8')
        except UnicodeError:
            raise HTTPException(400, "密碼含無效字元") from None
    result = await run_in_threadpool(_set_identity, uid, username, name.strip(), current)
    if result["relogin_required"]:
        request.session.clear()
    return _result(result)
