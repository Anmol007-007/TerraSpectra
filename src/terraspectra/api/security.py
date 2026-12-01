"""API security helpers: optional API key auth, rate limiting, upload validation, and path guards."""

from __future__ import annotations

import hmac
import re
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from terraspectra.api.middleware import request_id_ctx
from terraspectra.api.schemas import ErrorDetail, ErrorResponse
from terraspectra.core.settings import settings

ALLOWED_RASTER_EXTENSIONS = frozenset({".tif", ".tiff", ".h5", ".hdf5", ".npz"})
ALLOWED_RASTER_MIME_TYPES = frozenset(
    {
        "image/tiff",
        "image/x-tiff",
        "application/x-hdf",
        "application/x-hdf5",
        "application/octet-stream",
        "application/zip",
        "application/x-npz",
    }
)
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]")
_PUBLIC_PATHS = frozenset({"/health", "/version", "/metrics", "/docs", "/redoc", "/openapi.json"})


def sanitize_filename(raw_name: str | None) -> str:
    """Sanitize an untrusted upload filename, preventing traversal and control chars."""
    if not raw_name or not raw_name.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "INVALID_FILENAME", "message": "Filename must not be empty"},
        )
    # Strip any Windows or POSIX directory components
    base = raw_name.replace("\\", "/").split("/")[-1].strip()
    if not base or base in {".", ".."} or ".." in base:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "INVALID_FILENAME", "message": "Invalid or unsafe filename"},
        )
    cleaned = _SAFE_FILENAME_RE.sub("_", base).lstrip(".")
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "INVALID_FILENAME", "message": "Filename contains no valid characters"},
        )
    if len(cleaned) > 128:
        stem = Path(cleaned).stem[:110]
        suffix = Path(cleaned).suffix[:16]
        cleaned = f"{stem}{suffix}"
    return cleaned


def validate_file_type(filename: str, content_type: str | None = None) -> str:
    """Validate raster file extension and optional MIME content type."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_RASTER_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "INVALID_FILE_TYPE",
                "message": (
                    f"Unsupported file extension '{ext}'. "
                    f"Allowed: {sorted(ALLOWED_RASTER_EXTENSIONS)}"
                ),
            },
        )
    if content_type is not None:
        normalized_ct = content_type.split(";")[0].strip().lower()
        if normalized_ct and normalized_ct not in ALLOWED_RASTER_MIME_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_FILE_TYPE",
                    "message": f"Unsupported content type '{normalized_ct}' for raster upload",
                },
            )
    return ext


def ensure_safe_path(base_dir: Path, target_path: Path) -> Path:
    """Resolve ``target_path`` and verify it stays strictly within ``base_dir``."""
    resolved_base = base_dir.resolve()
    resolved_target = target_path.resolve()
    if not resolved_target.is_relative_to(resolved_base):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "PATH_TRAVERSAL", "message": "Path escapes allowed storage directory"},
        )
    return resolved_target


def validate_upload_size(size_bytes: int, max_upload_mb: int) -> None:
    """Enforce maximum upload size limit in bytes."""
    max_bytes = max_upload_mb * 1024 * 1024
    if size_bytes > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={
                "code": "FILE_TOO_LARGE",
                "message": f"File exceeds maximum upload size of {max_upload_mb} MB",
            },
        )


def _auth_error_response(request: Request, status_code: int, code: str, message: str) -> JSONResponse:
    req_id = getattr(request.state, "request_id", request_id_ctx.get())
    payload = ErrorResponse(
        error=ErrorDetail(code=code, message=message, request_id=req_id)
    ).model_dump()
    return JSONResponse(status_code=status_code, content=payload)


class APIKeyAuthMiddleware(BaseHTTPMiddleware):
    """Optional API key authentication middleware (active when ``api_key`` is configured)."""

    def __init__(self, app: object, api_key: str | None = None) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self._explicit_api_key = api_key

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        configured_key = self._explicit_api_key if self._explicit_api_key is not None else settings.api_key
        if not configured_key or request.method == "OPTIONS" or request.url.path in _PUBLIC_PATHS:
            return await call_next(request)

        provided = request.headers.get("X-API-Key")
        if not provided:
            auth_header = request.headers.get("Authorization", "")
            if auth_header.lower().startswith("bearer "):
                provided = auth_header[7:].strip()

        if not provided or not hmac.compare_digest(provided, configured_key):
            return _auth_error_response(
                request,
                status.HTTP_401_UNAUTHORIZED,
                "UNAUTHORIZED",
                "Valid API key required in X-API-Key or Authorization Bearer header",
            )
        return await call_next(request)


class SlidingWindowRateLimiter:
    """Thread-safe per-client sliding-window rate limiter."""

    def __init__(self, max_requests: int = 120, window_seconds: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, client_key: str) -> tuple[bool, int]:
        """Check if ``client_key`` is within its quota; returns (allowed, retry_after_sec)."""
        if self.max_requests <= 0:
            return True, 0
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits[client_key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - q[0])) + 1)
                return False, retry_after
            q.append(now)
            # Prune idle client keys periodically to bound memory
            if len(self._hits) > 10_000:
                stale = [k for k, dq in self._hits.items() if not dq or dq[-1] <= cutoff]
                for k in stale:
                    del self._hits[k]
            return True, 0


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Per-IP sliding-window rate limiting middleware."""

    def __init__(
        self,
        app: object,
        limiter: SlidingWindowRateLimiter | None = None,
    ) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self._limiter = limiter or SlidingWindowRateLimiter(max_requests=120, window_seconds=60.0)

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.url.path in {"/health", "/metrics"}:
            return await call_next(request)
        client_ip = request.client.host if request.client else "unknown"
        allowed, retry_after = self._limiter.allow(client_ip)
        if not allowed:
            resp = _auth_error_response(
                request,
                status.HTTP_429_TOO_MANY_REQUESTS,
                "RATE_LIMIT_EXCEEDED",
                "Too many requests; please retry later",
            )
            resp.headers["Retry-After"] = str(retry_after)
            return resp
        return await call_next(request)
