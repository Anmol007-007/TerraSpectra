"""Prediction submission endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from terraspectra.api.deps import get_job_service, get_model_service, get_scene_catalog
from terraspectra.api.schemas import PredictAcceptedResponse, PredictRequest
from terraspectra.api.services.jobs import JobService
from terraspectra.api.services.registry import ModelRegistryService
from terraspectra.data.catalog import SceneCatalog

router = APIRouter(prefix="/v1", tags=["predict"])


@router.post("/predict", response_model=PredictAcceptedResponse, status_code=status.HTTP_202_ACCEPTED)
async def submit_prediction(
    req: PredictRequest,
    catalog: SceneCatalog = Depends(get_scene_catalog),
    model_svc: ModelRegistryService = Depends(get_model_service),
    job_svc: JobService = Depends(get_job_service),
) -> PredictAcceptedResponse:
    """Queue an asynchronous blight forecasting job for the requested scene."""
    scene = catalog.get(req.scene_id)
    if scene is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "SCENE_NOT_FOUND", "message": f"Scene '{req.scene_id}' not found"},
        )

    if req.model_id is not None:
        loaded_ids = {m.model_id for m in model_svc.list_models()}
        if req.model_id not in loaded_ids:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "MODEL_NOT_FOUND", "message": f"Model '{req.model_id}' not found"},
            )

    return job_svc.submit_prediction(req=req, scene=scene, registry_svc=model_svc)
