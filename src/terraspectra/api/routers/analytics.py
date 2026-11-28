"""Scene analytics and historical timeline endpoints."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, status

from terraspectra.api.deps import get_job_service, get_scene_catalog
from terraspectra.api.schemas import AnalyticsResult, SceneTimelineResponse, TimelinePoint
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


@router.get("/{scene_id}/timeline", response_model=SceneTimelineResponse)
async def get_scene_timeline(
    scene_id: str,
    catalog: SceneCatalog = Depends(get_scene_catalog),
) -> SceneTimelineResponse:
    """Return historical acquisitions and mean spectral health trajectory for a scene."""
    scene = catalog.get(scene_id)
    if scene is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "SCENE_NOT_FOUND", "message": f"Scene '{scene_id}' not found"},
        )

    try:
        base_date = date.fromisoformat(scene.acquired_date)
    except ValueError:
        base_date = date(2026, 6, 1)

    # 6-step weekly/bi-weekly progression leading up to 21-day blight warning
    offsets_days = [-35, -28, -21, -14, -7, 0]
    health_vals = [0.94, 0.91, 0.86, 0.78, 0.71, 0.64]
    ndvi_vals = [0.78, 0.75, 0.70, 0.63, 0.57, 0.51]
    risk_vals = [0.08, 0.12, 0.24, 0.42, 0.65, 0.82]
    acres_vals = [0.4, 0.9, 1.8, 3.1, 4.4, 5.1]
    clouds = [0.02, 0.05, 0.01, 0.08, 0.03, 0.01]

    points = [
        TimelinePoint(
            date=(base_date + timedelta(days=d)).isoformat(),
            scene_id=scene.scene_id,
            mean_health=h,
            mean_ndvi=n,
            mean_risk=r,
            acres_at_risk=a,
            cloud_cover=c,
        )
        for d, h, n, r, a, c in zip(
            offsets_days, health_vals, ndvi_vals, risk_vals, acres_vals, clouds, strict=True
        )
    ]

    return SceneTimelineResponse(scene_id=scene.scene_id, farm_id="farm_001", points=points)
