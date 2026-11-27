"""TerraSpectra FastAPI application factory, lifespan, middleware, and exception handlers."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from terraspectra import __version__
from terraspectra.api.middleware import (
    RequestIDMiddleware,
    RequestLoggingMiddleware,
    request_id_ctx,
)
from terraspectra.api.routers import analytics, health, jobs, predict, scenes
from terraspectra.api.schemas import ErrorDetail, ErrorResponse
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


def create_app() -> FastAPI:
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

    # Middlewares (outermost runs first: RequestID -> Logging -> CORS)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(RequestIDMiddleware)

    # Global exception handlers
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        if isinstance(exc.detail, dict):
            code = str(exc.detail.get("code", f"HTTP_{exc.status_code}"))
            message = str(exc.detail.get("message", exc.detail))
        else:
            code = f"HTTP_{exc.status_code}"
            message = str(exc.detail)
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(code, message, request),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_error_payload("VALIDATION_ERROR", str(exc.errors()), request),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled API exception: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload("INTERNAL_ERROR", "An unexpected internal error occurred", request),
        )

    # Mount routers
    app.include_router(health.router)
    app.include_router(scenes.router)
    app.include_router(predict.router)
    app.include_router(jobs.router)
    app.include_router(analytics.router)

    return app


app: FastAPI = create_app()
