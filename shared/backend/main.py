from render_auth_guard import RenderAuthGuard
import os

from fastapi import Request
from fastapi.responses import RedirectResponse
from database.home_stats import get_home_stats
from backend.landmark_converter import convert_landmarks
from backend.analyzer_manager import analyzer_manager
from contextlib import closing
from starlette.middleware.sessions import SessionMiddleware
from fastapi import FastAPI, HTTPException
import sqlite3

from database.workout_repository import (
    DB_PATH,
    save_rep_result,
    save_rep_result_for_user
)
from datetime import datetime, timezone
from database.workout_repository import save_workout
from pydantic import BaseModel, Field
from database.chart_data import get_user_chart_data

from database.user_auth import register_user, authenticate_user


app = FastAPI(
    title="Reverse Fly AI Coach API",
    description="俯身飛鳥 AI 教練後端",
    version="1.0.0"
)

IS_RENDER = os.getenv("RENDER") == "true"
SESSION_SECRET = os.environ["SESSION_SECRET"]

# Render 使用暫存資料庫，服務重新啟動後使舊 Session 失效
if IS_RENDER:
    SESSION_SECRET += ":" + os.urandom(32).hex()

app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    session_cookie="reverse_fly_integrated",
    max_age=3600,
    same_site="lax",
    https_only=IS_RENDER
)

if IS_RENDER:
    app.add_middleware(RenderAuthGuard)


class RegisterRequest(BaseModel):
    username: str = Field(min_length=4, max_length=30)
    password: str = Field(min_length=12, max_length=1024)


@app.get("/", include_in_schema=False)
def home(request: Request):
    return RedirectResponse("/home" if request.session.get("user_id") else "/login",
                            status_code=303, headers={"Cache-Control": "no-store"})


@app.get("/health")
def health_check():
    return {
        "status": "ok"
    }


@app.post("/register", status_code=201)
def register(request: RegisterRequest):
    try:
        user_id = register_user(
            username=request.username,
            password=request.password
        )

        return {
            "message": "註冊成功",
            "user_id": user_id
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

class LoginRequest(BaseModel):
    username: str = Field(
        max_length=30 if IS_RENDER else None
    )
    password: str = Field(
        max_length=1024 if IS_RENDER else None
    )



@app.post("/login")
def login(
    data: LoginRequest,
    request: Request
):
    user_id = authenticate_user(
        username=data.username,
        password=data.password
    )

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="帳號或密碼錯誤"
        )

    # 清除舊 Session，建立目前登入使用者的身分
    request.session.clear()
    request.session["user_id"] = user_id

    return {
        "message": "登入成功，已建立 Session",
        "user_id": user_id
    }

@app.get("/me")
def get_current_user(request: Request):

    user_id = request.session.get("user_id")

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="尚未登入，請先登入帳號"
        )

    return {
        "message": "已登入",
        "user_id": user_id
    }

@app.post("/logout")
def logout(request: Request):
    request.session.clear()

    return {
        "message": "登出成功"
    }

@app.get("/my/chart-data")
def my_chart_data(request: Request):

    # 從登入 Session 取得使用者 ID
    user_id = request.session.get("user_id")

    # 未登入者不能查詢訓練紀錄
    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="尚未登入，無法查看個人訓練紀錄"
        )

    # 只查詢目前登入者的資料
    chart_data = get_user_chart_data(user_id)

    return {
        "message": "個人歷史成績查詢成功",
        "chart_data": chart_data
    }

class WorkoutRequest(BaseModel):
    completed_sets: int = Field(ge=0, le=100)
    total_reps: int = Field(ge=0, le=10000)
    duration_seconds: float = Field(ge=0, le=86400)
    error_count: int = Field(ge=0, le=10000)


@app.post("/my/workouts", status_code=201)
def create_my_workout(
    data: WorkoutRequest,
    request: Request
):
    # 由後端 Session 決定使用者身分
    user_id = request.session.get("user_id")

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="尚未登入，無法儲存訓練紀錄"
        )

    # 使用伺服器時間，避免前端任意修改日期
    started_at = datetime.now(
        timezone.utc
    ).isoformat()

    session_id = save_workout(
        user_id=user_id,
        started_at=started_at,
        completed_sets=data.completed_sets,
        total_reps=data.total_reps,
        duration_seconds=data.duration_seconds,
        error_count=data.error_count
    )

    return {
        "message": "訓練紀錄儲存成功",
        "session_id": session_id
    }

class RepResultRequest(BaseModel):
    rep_number: int = Field(ge=1, le=10000)
    status: str
    errors: list[str] = Field(default_factory=list)



@app.post("/my/workouts/{session_id}/reps", status_code=201)
def create_rep_result(
    session_id: int,
    data: RepResultRequest,
    request: Request
):
    # 1. 從 Session 取得登入者身分
    user_id = request.session.get("user_id")

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="尚未登入，無法儲存動作結果"
        )

    # 2. 同一資料庫交易中檢查權限並寫入動作
    try:
        save_rep_result_for_user(
            user_id=user_id,
            session_id=session_id,
            rep_number=data.rep_number,
            errors=data.errors,
            status=data.status
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail="找不到此訓練紀錄"
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    except sqlite3.IntegrityError as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise HTTPException(
                status_code=409,
                detail="這次訓練的動作編號已存在，請勿重複提交"
            ) from exc

        raise

    return {
        "message": "單次動作結果儲存成功",
        "session_id": session_id,
        "rep_number": data.rep_number,
        "status": data.status
    }

@app.post("/my/workouts/{session_id}/start-analysis")
def start_workout_analysis(
    session_id: int,
    request: Request
):
    # 取得目前登入者
    user_id = request.session.get("user_id")

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="尚未登入，無法開始動作分析"
        )

    # 確認訓練紀錄屬於目前登入者
    with closing(sqlite3.connect(DB_PATH)) as conn:
        row = conn.execute("""
            SELECT session_id
            FROM workout_sessions
            WHERE session_id = ? AND user_id = ?
        """, (session_id, user_id)).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="找不到此訓練紀錄"
        )

    # 為這次訓練建立獨立分析器
    try:
        analyzer_manager.start(user_id, session_id)

    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc)
        ) from exc

    return {
        "message": "動作分析已開始",
        "session_id": session_id,
        "count": 0
    }

class AnalyzeFrameRequest(BaseModel):
    landmarks: list[dict]
    frame_id: int | None = None


@app.post("/my/workouts/{session_id}/analyze-frame")
def analyze_workout_frame(
    session_id: int,
    data: AnalyzeFrameRequest,
    request: Request
):
    # 1. 確認使用者已登入
    user_id = request.session.get("user_id")

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="尚未登入，無法進行動作分析"
        )

    # 2. 確認訓練紀錄屬於目前登入者
    with closing(sqlite3.connect(DB_PATH)) as conn:
        row = conn.execute("""
            SELECT session_id
            FROM workout_sessions
            WHERE session_id = ? AND user_id = ?
        """, (session_id, user_id)).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="找不到此訓練紀錄"
        )

    # 3. 將 JSON 關鍵點轉成 Python 物件
    try:
        landmarks = convert_landmarks(data.landmarks)

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    # 4. 使用該次訓練的分析器處理影格
    try:
       
        result = analyzer_manager.update_and_save(
            user_id=user_id,
            session_id=session_id,
            landmarks=landmarks,
            frame_id=data.frame_id
        )


    except LookupError as exc:
        raise HTTPException(
            status_code=409,
            detail="請先開始動作分析"
        ) from exc
    
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    except sqlite3.IntegrityError as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise HTTPException(
                status_code=409,
                detail="動作編號已存在，請勿重複提交"
            ) from exc

        raise

    
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    except sqlite3.IntegrityError as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise HTTPException(
                status_code=409,
                detail="動作編號已存在，請勿重複提交"
            ) from exc

        raise


    return {
        "message": "影格分析成功",
        "session_id": session_id,
        "analysis": result
    }

@app.post("/my/workouts/{session_id}/stop-analysis")
def stop_workout_analysis(
    session_id: int,
    request: Request
):
    # 1. 確認使用者已登入
    user_id = request.session.get("user_id")

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="尚未登入，無法結束動作分析"
        )

    # 2. 確認訓練紀錄屬於目前登入者
    with closing(sqlite3.connect(DB_PATH)) as conn:
        row = conn.execute("""
            SELECT session_id
            FROM workout_sessions
            WHERE session_id = ? AND user_id = ?
        """, (session_id, user_id)).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="找不到此訓練紀錄"
        )

    # 3. 清除這次訓練的分析器
    try:
        analyzer_manager.stop(
            user_id=user_id,
            session_id=session_id
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=409,
            detail="這次訓練尚未開始分析或已經結束"
        ) from exc

    return {
        "message": "動作分析已結束",
        "session_id": session_id
    }

@app.get("/api/home")
def get_my_home(request: Request):
    # 確認使用者已登入
    user_id = request.session.get("user_id")

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="尚未登入"
        )

    # 取得個人訓練統計
    stats = get_home_stats(user_id)

    return {
        "stats": stats
    }
