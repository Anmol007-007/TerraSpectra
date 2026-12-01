"""FastAPI middlewares for request correlation IDs and structured request logging."""

from __future__ import annotations

import logging
import re
import time
import uuid
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("terraspectra.api")

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")
_SAFE_REQ_ID_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Attach a unique X-Request-ID header and contextvar to every HTTP request."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        raw_id = request.headers.get("X-Request-ID", "")
        req_id = raw_id if _SAFE_REQ_ID_RE.match(raw_id) else uuid.uuid4().hex[:12]
        token = request_id_ctx.set(req_id)
        request.state.request_id = req_id
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            return response
        finally:
            request_id_ctx.reset(token)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log HTTP method, path, status code, duration, and request_id."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        from terraspectra.api.metrics import metrics_registry

        start = time.perf_counter()
        req_id = getattr(request.state, "request_id", request_id_ctx.get())
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        route = request.scope.get("route")
        route_path = getattr(route, "path", None) or "/unmatched"
        metrics_registry.inc_http_request(request.method, route_path, response.status_code)
        logger.info(
            "http_request method=%s path=%s status=%d duration_ms=%.2f request_id=%s",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
            req_id,
        )
        return response
