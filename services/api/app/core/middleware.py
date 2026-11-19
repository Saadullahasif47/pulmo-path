"""Request context middleware: request IDs, access logging and the last-resort error envelope."""

import logging
import time

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import Settings
from app.core.errors import INTERNAL_ERROR_CODE, INTERNAL_ERROR_MESSAGE, envelope_response
from app.core.request_context import (
    REQUEST_ID_HEADER,
    accept_or_new,
    reset_request_id,
    set_request_id,
)

logger = logging.getLogger("lungguard.access")


class RequestContextMiddleware:
    """Pure ASGI middleware (no BaseHTTPMiddleware, so streaming and context vars behave).

    - Assigns a request ID (a caller's UUID is reused, anything else is replaced) and returns it
      in the ``X-Request-ID`` response header.
    - Writes one access log line per request with allowlisted fields only. The path is logged
      without its query string.
    - Turns any unhandled exception into the ``internal_error`` envelope, logging the exception
      type and stack frames but never its message.
    """

    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app = app
        self.settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = accept_or_new(Headers(scope=scope).get(REQUEST_ID_HEADER))
        token = set_request_id(request_id)
        started = time.perf_counter()
        status_code = 500
        response_started = False

        async def send_with_request_id(message: Message) -> None:
            nonlocal status_code, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status_code = message["status"]
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception:
            logger.exception("unhandled_exception")
            if response_started:
                raise
            response = envelope_response(500, INTERNAL_ERROR_CODE, INTERNAL_ERROR_MESSAGE)
            await response(scope, receive, send_with_request_id)
        finally:
            logger.info(
                "request",
                extra={
                    "method": scope["method"],
                    "endpoint": scope["path"],
                    "status_code": status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                    "release_version": self.settings.release_version,
                    "git_sha": self.settings.git_sha,
                },
            )
            reset_request_id(token)
