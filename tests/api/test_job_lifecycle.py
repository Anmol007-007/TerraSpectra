"""Unit and integration tests for job store, worker pool, transitions, timeouts, and cleanup."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from terraspectra.api.schemas import PredictRequest
from terraspectra.api.services.cache import DiskResultCache
from terraspectra.api.services.job_store import (
    InMemoryJobStore,
    InvalidJobTransitionError,
    JobRecord,
    SQLiteJobStore,
    WorkerPoolExecutor,
    can_transition,
)
from terraspectra.api.services.jobs import JobService
from terraspectra.api.services.registry import ModelRegistryService
from terraspectra.core.schemas import GeoBounds, JobStatus, SceneMetadata


def _make_scene(scene_id: str = "farm_001") -> SceneMetadata:
    return SceneMetadata(
        scene_id=scene_id,
        path="data/synthetic/farm_001.tif",
        format="GeoTIFF",
        bands=224,
        rows=67,
        cols=67,
        crs="EPSG:4326",
        bounds=GeoBounds(west=77.09, south=28.61, east=77.1105, north=28.6285),
        gsd_m=30.0,
        acquired_date="2026-06-01",
        sensor="Hyperion-Synth",
        size_mb=1.0,
    )


def test_in_memory_and_sqlite_job_stores(tmp_path: Path) -> None:
    req = PredictRequest(scene_id="farm_001")
    scene = _make_scene()

    for store in (InMemoryJobStore(), SQLiteJobStore(tmp_path / "jobs.db")):
        rec = JobRecord(job_id="job_1", req=req, scene=scene)
        store.create(rec)
        fetched = store.get("job_1")
        assert fetched is not None
        assert fetched.status == JobStatus.QUEUED

        rec.status = JobStatus.RUNNING
        rec.progress = 0.5
        rec.tiles_completed = 2
        rec.tiles_total = 4
        store.update(rec)

        updated = store.get("job_1")
        assert updated is not None
        assert updated.status == JobStatus.RUNNING
        assert updated.progress == 0.5
        assert len(store.list_jobs(status=JobStatus.RUNNING)) == 1
        assert store.delete("job_1") is True
        assert store.get("job_1") is None
        if isinstance(store, SQLiteJobStore):
            store.close()


def test_status_transitions_and_invalid_guard() -> None:
    assert can_transition(JobStatus.QUEUED, JobStatus.RUNNING)
    assert can_transition(JobStatus.RUNNING, JobStatus.SUCCEEDED)
    assert not can_transition(JobStatus.SUCCEEDED, JobStatus.RUNNING)
    assert not can_transition(JobStatus.CANCELLED, JobStatus.QUEUED)

    svc = JobService(max_workers=1)
    rec = JobRecord(job_id="job_tx", req=PredictRequest(scene_id="farm_001"), scene=_make_scene())
    svc.store.create(rec)

    svc.transition_status("job_tx", JobStatus.RUNNING, stage="tiling", progress=0.2)
    svc.transition_status("job_tx", JobStatus.SUCCEEDED, stage="completed", progress=1.0)

    with pytest.raises(InvalidJobTransitionError):
        svc.transition_status("job_tx", JobStatus.RUNNING)
    svc.shutdown()


def test_worker_pool_and_job_execution(tmp_path: Path) -> None:
    pool = WorkerPoolExecutor(max_workers=2)
    fut = pool.submit("t1", lambda x: x + 1, 41)
    assert fut.result(timeout=5) == 42
    pool.shutdown(wait=True)

    registry = ModelRegistryService()
    registry.startup(models_dir=tmp_path / "models", device_pref="cpu", run_warmup=False)
    cache = DiskResultCache(tmp_path / "cache")
    svc = JobService(max_workers=1, store=SQLiteJobStore(tmp_path / "jobs.db"), cache=cache)
    try:
        accepted = svc.submit_prediction(
            PredictRequest(scene_id="farm_001", tile_size=64, overlap=8),
            _make_scene(),
            registry_svc=registry,
        )
        for _ in range(200):
            st = svc.get_job(accepted.job_id)
            if st is not None and st.status in (JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED):
                break
            time.sleep(0.1)
        final_st = svc.get_job(accepted.job_id)
        assert final_st is not None
        assert final_st.status == JobStatus.SUCCEEDED
        assert final_st.progress == 1.0
        assert svc.get_result(accepted.job_id) is not None
    finally:
        svc.shutdown()
        registry.shutdown()


def test_job_cancellation_timeout_and_cleanup(tmp_path: Path) -> None:
    svc = JobService(max_workers=1, job_timeout_seconds=0.01)
    try:
        rec_cancel = JobRecord(
            job_id="job_cancel", req=PredictRequest(scene_id="farm_001"), scene=_make_scene()
        )
        svc.store.create(rec_cancel)
        cancelled = svc.cancel_job("job_cancel")
        assert cancelled is not None
        assert cancelled.status == JobStatus.CANCELLED
        assert svc.is_cancelled("job_cancel") is True

        rec_timeout = JobRecord(
            job_id="job_to",
            req=PredictRequest(scene_id="farm_001"),
            scene=_make_scene(),
            status=JobStatus.RUNNING,
            started_at="2020-01-01T00:00:00+00:00",
        )
        svc.store.create(rec_timeout)
        timed_out = svc.enforce_timeouts()
        assert timed_out == 1
        st = svc.get_job("job_to")
        assert st is not None
        assert st.status == JobStatus.FAILED
        assert "timeout" in (st.error or "").lower()

        removed = svc.cleanup_finished_jobs(max_age_seconds=0.0)
        assert removed >= 2
    finally:
        svc.shutdown()
