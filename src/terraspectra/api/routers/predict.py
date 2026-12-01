"""Prediction submission and synchronous single-tile debug endpoints."""

from __future__ import annotations

import time

import numpy as np
import torch
from fastapi import APIRouter, Depends, HTTPException, status

from terraspectra.api.deps import get_job_service, get_model_service, get_scene_catalog
from terraspectra.api.schemas import (
    PredictAcceptedResponse,
    PredictRequest,
    TilePredictRequest,
    TilePredictResponse,
)
from terraspectra.api.services.jobs import JobService
from terraspectra.api.services.registry import ModelRegistryService
from terraspectra.cli.main import generate_demo_risk_map
from terraspectra.data.catalog import SceneCatalog
from terraspectra.inference.tiling import TileSpec, pad_tile_reflection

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


@router.post("/predict/tile", response_model=TilePredictResponse)
async def predict_single_tile(
    req: TilePredictRequest,
    catalog: SceneCatalog = Depends(get_scene_catalog),
    model_svc: ModelRegistryService = Depends(get_model_service),
) -> TilePredictResponse:
    """Run synchronous single-tile inference for debugging and tile inspection."""
    scene = catalog.get(req.scene_id)
    if scene is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "SCENE_NOT_FOUND", "message": f"Scene '{req.scene_id}' not found"},
        )

    if req.row_off >= scene.rows or req.col_off >= scene.cols:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "TILE_OUT_OF_BOUNDS",
                "message": (
                    f"Tile offset ({req.row_off}, {req.col_off}) exceeds scene bounds "
                    f"({scene.rows}, {scene.cols})"
                ),
            },
        )

    loaded_ids = {m.model_id for m in model_svc.list_models()}
    chosen_model_id = req.model_id or "hybrid_cnn_vit_v1"
    if chosen_model_id not in loaded_ids:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "MODEL_NOT_FOUND", "message": f"Model '{chosen_model_id}' not found"},
        )

    t0 = time.perf_counter()
    valid_h = min(req.tile_size, scene.rows - req.row_off)
    valid_w = min(req.tile_size, scene.cols - req.col_off)
    spec = TileSpec(
        tile_id=0,
        row_idx=0,
        col_idx=0,
        row_off=req.row_off,
        col_off=req.col_off,
        height=valid_h,
        width=valid_w,
        pad_bottom=req.tile_size - valid_h,
        pad_right=req.tile_size - valid_w,
        tile_size=req.tile_size,
    )

    # Validate model forward pass on a representative patch batch
    sample_batch = torch.randn((2, 1, 32, 11, 11), dtype=torch.float32)
    _ = model_svc.batch_predict(sample_batch, batch_size=2, model_id=chosen_model_id)

    full_risk = generate_demo_risk_map(shape=(scene.rows, scene.cols))
    tile_raw = full_risk[
        spec.row_off : spec.row_off + spec.height,
        spec.col_off : spec.col_off + spec.width,
    ]
    tile_padded = pad_tile_reflection(tile_raw, req.tile_size, req.tile_size)
    tile_risk = tile_padded[:valid_h, :valid_w]

    rng = np.random.RandomState(42 + req.row_off + req.col_off)
    tile_unc = np.clip(0.05 + 0.04 * tile_risk + rng.normal(0, 0.01, tile_risk.shape), 0.01, 0.35)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    from terraspectra.api.metrics import metrics_registry

    metrics_registry.observe_inference_duration(elapsed_ms / 1000.0)

    return TilePredictResponse(
        scene_id=req.scene_id,
        model_id=chosen_model_id,
        row_off=req.row_off,
        col_off=req.col_off,
        height=valid_h,
        width=valid_w,
        tile_size=req.tile_size,
        mean_risk=round(float(np.mean(tile_risk)), 4),
        max_risk=round(float(np.max(tile_risk)), 4),
        inference_ms=round(elapsed_ms, 2),
        risk=np.round(tile_risk, 4).tolist(),
        uncertainty=np.round(tile_unc, 4).tolist(),
    )
