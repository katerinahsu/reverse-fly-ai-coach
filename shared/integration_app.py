
from pathlib import Path

from threading import Lock
from starlette.concurrency import run_in_threadpool
from werkzeug.test import Client
from web_app import app as vision
from backend.api import upload_video

vision.add_url_rule("/api/analyze-video", view_func=upload_video, methods=["POST"])
camera_lock = Lock()
video_lock = Lock()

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
    "video"
}


# ==============================
# 4. 連接 Flask 人體辨識服務
# ==============================

async def vision_request(request, path):

    # Keep the stateful camera serial, independent of video processing.
    video = path == "/api/analyze-video"
    limit = (101 if video else 2) * 1024 * 1024
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            raise HTTPException(413, "影片上限 100 MB，單張影像上限 2 MB")
        body.extend(chunk)
    headers = {key: request.headers[key] for key in ("Content-Type", "X-Session-ID")
               if key in request.headers}

    def dispatch():
        with (video_lock if video else camera_lock):
            result = Client(vision, use_cookies=False).open(
                path, method=request.method, query_string=request.url.query,
                data=bytes(body), headers=headers)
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

    return await vision_request(
        request,
        f"/api/{action}"
    )

@app.get("/{page}", include_in_schema=False)
async def frontend_page(page: str, request: Request):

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