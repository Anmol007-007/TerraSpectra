"""Scene catalog listing, metadata lookup, and raster upload endpoints."""

from __future__ import annotations

import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.responses import FileResponse

from terraspectra.api.deps import get_job_service, get_scene_catalog, get_settings
from terraspectra.api.schemas import SceneListResponse, SceneSummary, SceneUploadResponse
from terraspectra.api.security import (
    ALLOWED_RASTER_EXTENSIONS,
    ensure_safe_path,
    sanitize_filename,
    validate_file_type,
    validate_upload_size,
)
from terraspectra.api.services.cache import compute_etag, etag_matches
from terraspectra.api.services.jobs import JobService
from terraspectra.core.constants import GSD_METRES, M2_PER_ACRE
from terraspectra.core.paths import ensure_dir
from terraspectra.core.schemas import GeoBounds, SceneMetadata
from terraspectra.core.settings import Settings
from terraspectra.data.catalog import SceneCatalog

router = APIRouter(prefix="/v1/scenes", tags=["scenes"])

ALLOWED_EXTENSIONS = ALLOWED_RASTER_EXTENSIONS
_RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")


def _to_summary(meta: SceneMetadata) -> SceneSummary:
    acres_per_px = (meta.gsd_m * meta.gsd_m) / M2_PER_ACRE
    total_acres = round(meta.rows * meta.cols * acres_per_px, 2)
    return SceneSummary(
        scene_id=meta.scene_id,
        farm_id="farm_001",
        acquired_date=meta.acquired_date,
        sensor=meta.sensor,
        bands=meta.bands,
        rows=meta.rows,
        cols=meta.cols,
        gsd_m=meta.gsd_m,
        crs=meta.crs,
        bounds=list(meta.bounds.tuple),
        total_acres=total_acres,
    )


@router.get("", response_model=SceneListResponse)
async def list_scenes(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    catalog: SceneCatalog = Depends(get_scene_catalog),
) -> SceneListResponse:
    """List cataloged hyperspectral scenes with pagination."""
    all_scenes = catalog.list_scenes()
    sliced = all_scenes[offset : offset + limit]
    return SceneListResponse(
        items=[_to_summary(s) for s in sliced],
        total=len(all_scenes),
        limit=limit,
        offset=offset,
    )


@router.get("/{scene_id}", response_model=SceneSummary)
async def get_scene(
    scene_id: str,
    catalog: SceneCatalog = Depends(get_scene_catalog),
) -> SceneSummary:
    """Retrieve metadata and spatial bounds for a single scene."""
    meta = catalog.get(scene_id)
    if meta is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "SCENE_NOT_FOUND", "message": f"Scene '{scene_id}' not found"},
        )
    return _to_summary(meta)


@router.post("/upload", response_model=SceneUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_scene(
    file: UploadFile,
    cfg: Settings = Depends(get_settings),
    catalog: SceneCatalog = Depends(get_scene_catalog),
    job_svc: JobService = Depends(get_job_service),
) -> SceneUploadResponse:
    """Upload a GeoTIFF or HDF5 hyperspectral raster cube with streaming size and path checks."""
    safe_name = sanitize_filename(file.filename or "upload.tif")
    ext = validate_file_type(safe_name, file.content_type)

    ensure_dir(cfg.raw_data_dir)
    unique_name = f"{uuid.uuid4().hex[:8]}_{safe_name}"
    dest = ensure_safe_path(cfg.raw_data_dir, cfg.raw_data_dir / unique_name)

    chunk_size = 1024 * 1024
    size_bytes = 0
    try:
        with dest.open("wb") as out_fp:
            while True:
                chunk = await file.read(chunk_size)
                if not chunk:
                    break
                size_bytes += len(chunk)
                validate_upload_size(size_bytes, cfg.max_upload_mb)
                out_fp.write(chunk)
    except HTTPException:
        dest.unlink(missing_ok=True)
        raise

    if size_bytes == 0:
        dest.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "EMPTY_FILE", "message": "Uploaded file is empty"},
        )

    scene_id = Path(safe_name).stem
    size_mb = round(size_bytes / (1024 * 1024), 4)
    catalog.add(
        SceneMetadata(
            scene_id=scene_id,
            path=str(dest),
            format="HDF5" if ext in {".h5", ".hdf5"} else "GeoTIFF",
            bands=224,
            rows=67,
            cols=67,
            crs="EPSG:4326",
            bounds=GeoBounds(west=77.0900, south=28.6100, east=77.1105, north=28.6285),
            gsd_m=GSD_METRES,
            acquired_date="2026-06-01",
            sensor="Uploaded",
            size_mb=size_mb,
        )
    )
    catalog.save(cfg.catalog_path)
    job_svc.cache.invalidate_scene(scene_id)

    return SceneUploadResponse(scene_id=scene_id, filename=safe_name, size_mb=size_mb)


@router.get("/{scene_id}/raster")
async def download_scene_raster(
    scene_id: str,
    request: Request,
    cfg: Settings = Depends(get_settings),
    catalog: SceneCatalog = Depends(get_scene_catalog),
) -> Response:
    """Stream a scene raster file with HTTP Range (206 Partial Content) and ETag support."""
    meta = catalog.get(scene_id)
    if meta is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "SCENE_NOT_FOUND", "message": f"Scene '{scene_id}' not found"},
        )
    raster_path = ensure_safe_path(cfg.data_dir, Path(meta.path))
    if not raster_path.exists() or not raster_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "RASTER_NOT_FOUND", "message": f"Raster file for '{scene_id}' not on disk"},
        )

    file_size = raster_path.stat().st_size
    etag = compute_etag(f"{scene_id}:{file_size}:{raster_path.stat().st_mtime_ns}")
    if etag_matches(request.headers.get("if-none-match"), etag):
        return Response(
            status_code=status.HTTP_304_NOT_MODIFIED,
            headers={"ETag": etag, "Accept-Ranges": "bytes"},
        )

    range_header = request.headers.get("range")
    if not range_header:
        return FileResponse(
            path=raster_path,
            media_type="application/octet-stream",
            headers={
                "Accept-Ranges": "bytes",
                "Content-Length": str(file_size),
                "ETag": etag,
            },
        )

    match = _RANGE_RE.match(range_header.strip())
    if not match:
        return Response(
            status_code=status.HTTP_416_RANGE_NOT_SATISFIABLE,
            headers={"Content-Range": f"bytes */{file_size}"},
        )

    start_str, end_str = match.groups()
    if not start_str and not end_str:
        return Response(
            status_code=status.HTTP_416_RANGE_NOT_SATISFIABLE,
            headers={"Content-Range": f"bytes */{file_size}"},
        )

    if start_str and end_str:
        start = int(start_str)
        end = min(int(end_str), file_size - 1)
    elif start_str:
        start = int(start_str)
        end = file_size - 1
    else:
        suffix_len = int(end_str)
        start = max(0, file_size - suffix_len)
        end = file_size - 1

    if start >= file_size or start > end or file_size == 0:
        return Response(
            status_code=status.HTTP_416_RANGE_NOT_SATISFIABLE,
            headers={"Content-Range": f"bytes */{file_size}"},
        )

    length = end - start + 1
    with raster_path.open("rb") as fp:
        fp.seek(start)
        chunk = fp.read(length)

    return Response(
        content=chunk,
        status_code=status.HTTP_206_PARTIAL_CONTENT,
        media_type="application/octet-stream",
        headers={
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Accept-Ranges": "bytes",
            "Content-Length": str(len(chunk)),
            "ETag": etag,
        },
    )
