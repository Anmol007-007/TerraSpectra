"""TerraSpectra FastAPI application factory, lifespan, middleware, and exception handlers."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from terraspectra import __version__
from terraspectra.api.metrics import router as metrics_router
from terraspectra.api.middleware import (
    RequestIDMiddleware,
    RequestLoggingMiddleware,
    request_id_ctx,
)
from terraspectra.api.routers import analytics, health, jobs, predict, scenes
from terraspectra.api.schemas import ErrorDetail, ErrorResponse
from terraspectra.api.security import (
    APIKeyAuthMiddleware,
    RateLimitMiddleware,
    SlidingWindowRateLimiter,
)
from terraspectra.api.services.jobs import job_service
from terraspectra.api.services.registry import model_service
from terraspectra.core.settings import settings

logger = logging.getLogger("terraspectra.api")

OPENAPI_TAGS = [
    {"name": "system", "description": "Liveness, device status, and version metadata"},
    {"name": "models", "description": "Loaded hyperspectral inference models"},
    {"name": "scenes", "description": "Hyperspectral scene catalog and raster uploads"},
    {"name": "predict", "description": "Asynchronous blight forecasting inference"},
    {"name": "jobs", "description": "Prediction job polling, results, and risk zones"},
    {"name": "analytics", "description": "Farm-level acreage at risk and spectral anomalies"},
]


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize models on startup and release resources on shutdown."""
    model_service.startup(
        models_dir=settings.models_dir,
        device_pref=settings.device,
        run_warmup=True,
    )
    yield
    job_service.shutdown()
    model_service.shutdown()


def _error_payload(code: str, message: str, request: Request) -> dict[str, object]:
    req_id = getattr(request.state, "request_id", request_id_ctx.get())
    return ErrorResponse(
        error=ErrorDetail(code=code, message=message, request_id=req_id)
    ).model_dump()


def create_app(
    *,
    api_key: str | None = None,
    rate_limit_rpm: int | None = None,
) -> FastAPI:
    """Create and configure the TerraSpectra FastAPI application."""
    app = FastAPI(
        title="TerraSpectra API",
        description="Hyperspectral crop disease forecasting REST API (21-day blight warning)",
        version=__version__,
        openapi_tags=OPENAPI_TAGS,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # Middlewares (last added = outermost: CORS -> RequestID -> Logging -> RateLimit -> APIKey -> GZip)
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.add_middleware(APIKeyAuthMiddleware, api_key=api_key)
    rpm = settings.rate_limit_rpm if rate_limit_rpm is None else rate_limit_rpm
    app.add_middleware(
        RateLimitMiddleware,
        limiter=SlidingWindowRateLimiter(max_requests=rpm, window_seconds=60.0),
    )
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=[
            "Content-Type",
            "Authorization",
            "X-API-Key",
            "X-Request-ID",
            "Range",
            "If-None-Match",
        ],
        expose_headers=[
            "ETag",
            "Content-Range",
            "Accept-Ranges",
            "X-Request-ID",
            "Retry-After",
        ],
        max_age=600,
    )

    # Global exception handlers
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        if isinstance(exc.detail, dict):
            code = str(exc.detail.get("code", f"HTTP_{exc.status_code}"))
            message = str(exc.detail.get("message", exc.detail))
        else:
            code = f"HTTP_{exc.status_code}"
            message = str(exc.detail)
        req_id = getattr(request.state, "request_id", request_id_ctx.get())
        logger.warning(
            "http_error code=%s status=%d path=%s request_id=%s message=%s",
            code,
            exc.status_code,
            request.url.path,
            req_id,
            message,
            extra={"error_code": code, "request_id": req_id},
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(code, message, request),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        req_id = getattr(request.state, "request_id", request_id_ctx.get())
        logger.warning(
            "validation_error path=%s request_id=%s",
            request.url.path,
            req_id,
            extra={"error_code": "VALIDATION_ERROR", "request_id": req_id},
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_error_payload("VALIDATION_ERROR", str(exc.errors()), request),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        req_id = getattr(request.state, "request_id", request_id_ctx.get())
        logger.exception(
            "Unhandled API exception: %s",
            exc,
            extra={"error_code": "INTERNAL_ERROR", "request_id": req_id},
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload("INTERNAL_ERROR", "An unexpected internal error occurred", request),
        )

    # Mount routers
    app.include_router(health.router)
    app.include_router(metrics_router)
    app.include_router(scenes.router)
    app.include_router(predict.router)
    app.include_router(jobs.router)
    app.include_router(analytics.router)

    return app


app: FastAPI = create_app()
