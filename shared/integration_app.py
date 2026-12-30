import os
import asyncio
from pathlib import Path
from uuid import UUID, uuid4
from pydantic import ValidationError
from fastapi.responses import JSONResponse
from backend import reports
from backend.training import recording

from threading import Lock
from starlette.concurrency import run_in_threadpool
from werkzeug.test import Client
from web_app import app as vision, close_detector
from render_guard import RenderVisionGuard
from backend.api import upload_video

vision.config["RECORDING_ANALYZER"] = recording
vision.add_url_rule("/api/analyze-video", view_func=upload_video, methods=["POST"])
camera_lock = Lock()
video_lock = Lock()

IS_RENDER = os.getenv("RENDER") == "true"
render_guard = RenderVisionGuard()


def close_render_camera():
    with camera_lock:
        close_detector()

from fastapi import Request, HTTPException
from fastapi.responses import (
    FileResponse,
    RedirectResponse,
    Response
)
from fastapi.staticfiles import StaticFiles

from backend.main import app
from backend.profile_routes import router as profile_router

app.include_router(profile_router)
app.include_router(reports.router)


# ==============================
# 1. 前端檔案位置
# ==============================

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"




# ==============================
# 2. 靜態檔案
# ==============================

app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_DIR / "static"),
    name="frontend-static"
)


# ==============================
# 3. 前端網頁
# ==============================

PUBLIC_PAGES = {"login", "register"}

PROTECTED_PAGES = {
    "home",
    "settings",
    "history",
    "errors",
    "summary",
    "motion",
    "video"
}


# ==============================
# 4. 連接 Flask 人體辨識服務
# ==============================

async def vision_request(request, path):

    # Keep the stateful camera serial, independent of video processing.
    video = path == "/api/analyze-video"
    if video:
        # Only one explicit opt-in may create a history record.
        values = request.query_params.getlist("save")
        if values and values not in (["true"], ["false"]):
            raise HTTPException(422, "save 只能指定一次，且必須是 true 或 false")
        save_video = values == ["true"]
    video_limit_mb = 20 if IS_RENDER else 100
    limit = (video_limit_mb + 1 if video else 2) * 1024 * 1024
    body = bytearray()

    async def read_body():
        async for chunk in request.stream():
            if len(body) + len(chunk) > limit:
                raise HTTPException(
                    413,
                    f"影片上傳請求上限 {video_limit_mb + 1} MB（含表單資料），單張影像上限 2 MB"
                )
            body.extend(chunk)

    if IS_RENDER:
        try:
            await asyncio.wait_for(
                read_body(),
                timeout=60 if video else 10
            )
        except asyncio.TimeoutError:
            raise HTTPException(408, "影像上傳逾時，請重新操作")
    else:
        await read_body()
    headers = {key: request.headers[key] for key in ("Content-Type", "X-Session-ID")
               if key in request.headers}

    uid = request.session["user_id"]
    try:
        if video:
            plan = reports.Plan.model_validate(dict(request.query_params))
            token = str(UUID(request.headers.get("X-Upload-ID", str(uuid4()))))
        elif path == "/api/analyze" and request.headers.get("X-Workout"):
            token = str(UUID(request.headers["X-Workout"]))
            group = int(request.headers["X-Set"])
            part = int(request.headers["X-Part"])
            target_reps = int(request.headers.get("X-Target-Reps", "50"))
            if not (1 <= group <= 10 and part >= 0 and 1 <= target_reps <= 50):
                raise ValueError
    except (KeyError, ValueError, ValidationError):
        raise HTTPException(422, "請檢查訓練設定與重量")

    def dispatch():
        with (video_lock if video else camera_lock):
            result = Client(vision, use_cookies=False).open(
                path, method=request.method, query_string=request.url.query,
                data=bytes(body), headers=headers)
            # Serialized with the camera so a late calibration cannot recreate the entry.
            if path == "/api/stop" and request.headers.get("X-Workout"):
                reports.release_calibration(uid, request.headers["X-Workout"])
            if result.status_code == 200 and video:
                data = result.get_json()
                sid = None
                if (save_video and data["readable_frames"] > 0
                        and data["total_reps"] == len(data["reps"]) > 0):
                    sid = reports.save(uid, token, "video", plan, data)
                elif not save_video and data["total_reps"] and data.get("reference_axis"):
                    # The preview travels only in this response, never through the history store.
                    from backend.replay import motion
                    preview = motion(data)
                    if preview["clips"]:
                        data["preview_motion"] = preview
                data.pop("samples")
                data.update(saved=sid is not None, session_id=sid)
                return JSONResponse(data, headers={"Cache-Control":"private, no-store"})
            if result.status_code == 200 and path == "/api/analyze":
                data = result.get_json()
                calibrating = request.headers.get("X-Calibration") == "1"
                if "frames" in data:
                    # Same capture-time training section for every sample.
                    frames = data["frames"]
                    for frame in frames:
                        if request.headers.get("X-Workout"):
                            reports.live_frame(uid, token, group, part, frame, calibrating,
                                               target_reps=target_reps)
                        frame.pop("measurement", None)
                    return JSONResponse({"success": True, "count": len(frames), **frames[-1]})
                if request.headers.get("X-Workout"):
                    reports.live_frame(uid, token, group, part, data, calibrating)
                data.pop("measurement", None)
                return JSONResponse(data)
            return Response(result.data, status_code=result.status_code,
                            headers={"Content-Type": result.content_type})

    return await run_in_threadpool(dispatch)


# ==============================
# 5. 攝影機訓練頁面
# ==============================

@app.get("/training", include_in_schema=False)
async def training_page(request: Request):

    if not request.session.get("user_id"):

        return RedirectResponse(
            "/login",
            status_code=303
        )

    return await vision_request(request, "/")


# ==============================
# 6. 人體辨識 API
# ==============================

@app.post("/api/{action}")
async def vision_api(action: str, request: Request):

    if action not in {
        "analyze-video",
        "start",
        "calibrate",
        "analyze",
        "stop"
    }:
        raise HTTPException(status_code=404)

    if not request.session.get("user_id"):

        raise HTTPException(
            status_code=401,
            detail="請先登入帳號"
        )

    if IS_RENDER:
        return await render_guard.run(
            request,
            action,
            vision_request,
            close_render_camera
        )

    return await vision_request(
        request,
        f"/api/{action}"
    )

# Optional teaching media stays outside the static mount.
folder = Path(os.getenv("FLY_DEMO_DIR") or BASE_DIR / "teaching")
teaching = {name: folder / name for name in ("example.json", "example.mp4")}
if not all(p.is_file() for p in teaching.values()):
    teaching.clear()

@app.get("/api/teaching")
def teaching_status(request: Request):
    reports.user(request)
    return {"available":bool(teaching)}

@app.get("/{page}", include_in_schema=False)
async def frontend_page(page: str, request: Request):

    if page in teaching or (page == "compare" and teaching):
        if not request.session.get("user_id"):
            return RedirectResponse("/login", status_code=303)
        path = teaching.get(page, FRONTEND_DIR/"templates/motion.html")
        return FileResponse(path,headers={"Cache-Control":"private, no-store",
                                         "Cross-Origin-Resource-Policy":"same-origin"})
    if page not in PUBLIC_PAGES | PROTECTED_PAGES:
        raise HTTPException(status_code=404)

    if page in PROTECTED_PAGES:
        if not request.session.get("user_id"):
            return RedirectResponse(
                "/login",
                status_code=303
            )

    return FileResponse(
        FRONTEND_DIR / "templates" / f"{page}.html"
    )