"""Limit expensive inference requests on Render."""

import asyncio
import json
from time import monotonic

from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool


class RenderVisionGuard:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.pending = set()
        self.owner = None
        self.last_seen = 0.0
        self.idle_timeout = 120

    async def run(self, request, action, forward, close_camera):
        uid = request.session["user_id"]
        identity = (uid, request.headers.get("X-Session-ID"))

        exclusive = action in {"start", "analyze-video"}

        if not exclusive and self.owner != identity:
            raise HTTPException(409, "辨識工作階段已失效")

        if action in self.pending or (
            exclusive and self.pending
        ):
            raise HTTPException(423, "辨識服務使用中，請稍後再試")

        self.pending.add(action)

        try:
            async with self.lock:
                now = monotonic()

                if (
                    self.owner is not None
                    and now - self.last_seen > self.idle_timeout
                ):
                    try:
                        await run_in_threadpool(close_camera)
                    finally:
                        self.owner = None

                if exclusive:
                    if self.owner is not None:
                        raise HTTPException(
                            423,
                            "目前有人正在使用攝影機，請稍後再試"
                        )
                elif self.owner != identity:
                    raise HTTPException(
                        409,
                        "辨識工作階段已失效"
                    )

                response = await forward(
                    request,
                    f"/api/{action}"
                )

                if response.status_code == 200:
                    if action == "start":
                        data = json.loads(response.body)
                        session_id = data.get("session_id")

                        if not session_id:
                            await run_in_threadpool(close_camera)
                            raise HTTPException(
                                502,
                                "未取得辨識工作階段"
                            )

                        self.owner = (uid, session_id)
                        self.last_seen = monotonic()

                    elif action == "stop":
                        self.owner = None

                    elif action != "analyze-video":
                        self.last_seen = monotonic()

                return response

        finally:
            self.pending.discard(action)