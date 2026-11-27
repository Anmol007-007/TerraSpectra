"""System health, version, and model listing endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from terraspectra import __version__
from terraspectra.api.deps import get_model_service
from terraspectra.api.schemas import HealthResponse, ModelsListResponse, VersionResponse
from terraspectra.api.services.registry import ModelRegistryService

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["system"])
async def health(
    svc: ModelRegistryService = Depends(get_model_service),
) -> HealthResponse:
    """Liveness and compute device info endpoint."""
    models = svc.list_models()
    return HealthResponse(
        status="ok",
        version=__version__,
        device=str(svc.device),
        models_loaded=len(models),
    )


@router.get("/version", response_model=VersionResponse, tags=["system"])
async def version() -> VersionResponse:
    """Return application and active model version."""
    return VersionResponse(
        app_version=__version__,
        model_version="0.2.0",
        api_prefix="/v1",
    )


@router.get("/v1/models", response_model=ModelsListResponse, tags=["models"])
async def list_models(
    svc: ModelRegistryService = Depends(get_model_service),
) -> ModelsListResponse:
    """List all loaded inference models."""
    return ModelsListResponse(models=svc.list_models())
