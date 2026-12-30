import asyncio
from collections import deque
from time import monotonic

from starlette.responses import JSONResponse


class RenderAuthGuard:
    def __init__(self, app):
        self.app = app
        self.attempts = deque()
        self.busy = False

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or scope["path"] not in {"/login", "/register"}
        ):
            await self.app(scope, receive, send)
            return

        now = monotonic()

        while self.attempts and now - self.attempts[0] >= 60:
            self.attempts.popleft()

        if self.busy or len(self.attempts) >= 20:
            response = JSONResponse(
                {"detail": "登入或註冊請求過多，請稍後再試。"},
                status_code=429,
                headers={"Retry-After": "60"},
            )
            await response(scope, receive, send)
            return

        self.busy = True
        self.attempts.append(now)

        async def read_body():
            body = bytearray()

            while True:
                message = await receive()

                if message["type"] == "http.disconnect":
                    return None

                chunk = message.get("body", b"")

                if len(body) + len(chunk) > 16 * 1024:
                    raise OverflowError

                body.extend(chunk)

                if not message.get("more_body", False):
                    return bytes(body)

        try:
            try:
                body = await asyncio.wait_for(
                    read_body(),
                    timeout=10
                )

            except OverflowError:
                response = JSONResponse(
                    {"detail": "登入或註冊資料過大。"},
                    status_code=413,
                )
                await response(scope, receive, send)
                return

            except asyncio.TimeoutError:
                response = JSONResponse(
                    {"detail": "請求逾時，請重新操作。"},
                    status_code=408,
                )
                await response(scope, receive, send)
                return

            if body is None:
                return

            sent = False

            async def replay():
                nonlocal sent

                if not sent:
                    sent = True
                    return {
                        "type": "http.request",
                        "body": body,
                        "more_body": False,
                    }

                return await receive()

            await self.app(scope, replay, send)

        finally:
            self.busy = False