"""Asynchronous prediction job status, result, zones, and cancellation endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse

from terraspectra.api.deps import get_job_service
from terraspectra.api.schemas import (
    GeoJSONFeatureCollection,
    JobStatusResponse,
    PredictResultResponse,
)
from terraspectra.api.services.cache import compute_etag, etag_matches
from terraspectra.api.services.jobs import JobService
from terraspectra.core.schemas import JobStatus

router = APIRouter(prefix="/v1/jobs", tags=["jobs"])


@router.get("/{job_id}", response_model=JobStatusResponse)
async def get_job_status(
    job_id: str,
    job_svc: JobService = Depends(get_job_service),
) -> JobStatusResponse:
    """Retrieve current status and progress of a prediction job."""
    job = job_svc.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "JOB_NOT_FOUND", "message": f"Job '{job_id}' not found"},
        )
    return job


@router.delete("/{job_id}", response_model=JobStatusResponse)
async def cancel_job(
    job_id: str,
    job_svc: JobService = Depends(get_job_service),
) -> JobStatusResponse:
    """Cancel a queued or running prediction job."""
    job = job_svc.cancel_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "JOB_NOT_FOUND", "message": f"Job '{job_id}' not found"},
        )
    return job


@router.get("/{job_id}/result", response_model=PredictResultResponse)
async def get_job_result(
    job_id: str,
    request: Request,
    job_svc: JobService = Depends(get_job_service),
) -> Response:
    """Retrieve the full prediction grid, risk zones, and analytics for a completed job."""
    job = job_svc.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "JOB_NOT_FOUND", "message": f"Job '{job_id}' not found"},
        )
    if job.status != JobStatus.SUCCEEDED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "JOB_NOT_READY", "message": f"Job '{job_id}' is in state '{job.status.value}'"},
        )
    result = job_svc.get_result(job_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "RESULT_NOT_FOUND", "message": f"Result for '{job_id}' missing"},
        )
    payload_bytes = result.model_dump_json().encode("utf-8")
    etag = compute_etag(payload_bytes)
    if etag_matches(request.headers.get("if-none-match"), etag):
        return Response(
            status_code=status.HTTP_304_NOT_MODIFIED,
            headers={"ETag": etag, "Cache-Control": "public, max-age=300"},
        )
    return Response(
        content=payload_bytes,
        media_type="application/json",
        headers={"ETag": etag, "Cache-Control": "public, max-age=300"},
    )


@router.get("/{job_id}/zones", response_model=GeoJSONFeatureCollection)
async def get_job_zones(
    job_id: str,
    request: Request,
    job_svc: JobService = Depends(get_job_service),
) -> Response:
    """Retrieve GeoJSON FeatureCollection of detected risk zones for a completed job."""
    job = job_svc.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "JOB_NOT_FOUND", "message": f"Job '{job_id}' not found"},
        )
    zones = job_svc.get_zones(job_id)
    if zones is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "ZONES_NOT_READY", "message": f"Zones for '{job_id}' not ready"},
        )
    payload_bytes = zones.model_dump_json().encode("utf-8")
    etag = compute_etag(payload_bytes)
    if etag_matches(request.headers.get("if-none-match"), etag):
        return Response(
            status_code=status.HTTP_304_NOT_MODIFIED,
            headers={"ETag": etag, "Cache-Control": "public, max-age=300"},
        )
    return Response(
        content=payload_bytes,
        media_type="application/json",
        headers={"ETag": etag, "Cache-Control": "public, max-age=300"},
    )
