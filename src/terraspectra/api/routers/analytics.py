"""Scene analytics endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from terraspectra.api.deps import get_job_service, get_scene_catalog
from terraspectra.api.schemas import AnalyticsResult
from terraspectra.api.services.jobs import JobService
from terraspectra.data.catalog import SceneCatalog

router = APIRouter(prefix="/v1/scenes", tags=["analytics"])


@router.get("/{scene_id}/analytics", response_model=AnalyticsResult)
async def get_scene_analytics(
    scene_id: str,
    catalog: SceneCatalog = Depends(get_scene_catalog),
    job_svc: JobService = Depends(get_job_service),
) -> AnalyticsResult:
    """Return acreage at risk, state breakdown, and spectral anomalies for a scene."""
    scene = catalog.get(scene_id)
    if scene is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "SCENE_NOT_FOUND", "message": f"Scene '{scene_id}' not found"},
        )
    return job_svc.get_scene_analytics(scene_id, scene)
