# Prediction Job Lifecycle

TerraSpectra executes hyperspectral inference asynchronously through `JobService` (`src/terraspectra/api/services/jobs.py`), backed by a pluggable `JobStore` (`InMemoryJobStore` or `SQLiteJobStore`) and `WorkerPoolExecutor` (`src/terraspectra/api/services/job_store.py`).

## State Machine

```text
  POST /v1/predict
         │
         ▼
     [queued] ──────────────────┐
         │                      │ DELETE /v1/jobs/{job_id}
         ▼                      ▼
     [running] ────────────► [cancelled]
      │     │
      │     └─ exception / timeout ──► [failed]
      │
      └─ all tiles stitched & zones extracted ──► [succeeded]
```

Terminal states (`succeeded`, `failed`, `cancelled`) cannot transition to any other state; attempting an invalid transition raises `InvalidJobTransitionError`.

## Stages & Progress

1. `queued` (`0.0`): Job persisted in `JobStore` and submitted to `WorkerPoolExecutor`.
2. `initializing` (`0.15`): Worker picks up the job and computes the tile grid.
3. `tiling` (`0.15` → `0.60`): Batches are evaluated per tile; `tiles_completed` and `tiles_total` update after each tile, checking `is_cancelled` and `job_timeout_seconds`.
4. `stitching` (`0.65`): Calibrated risk, severity, and uncertainty grids are assembled.
5. `postprocessing` (`0.85`): Risk zones (GeoJSON) and farm analytics are extracted.
6. `completed` (`1.0`): Full `PredictResultResponse` is persisted and cached.

## Timeouts, Cancellation & Cleanup

- **Timeouts**: `JobService._check_timeout` (and `enforce_timeouts()`) marks jobs exceeding `job_timeout_seconds` as `failed`.
- **Cancellation**: `DELETE /v1/jobs/{job_id}` cancels pending futures in `WorkerPoolExecutor`, transitions the job to `cancelled`, and causes running workers to exit cleanly at the next tile boundary.
- **Cleanup**: `cleanup_finished_jobs(max_age_seconds, max_entries)` purges expired terminal jobs automatically on new submissions and can be invoked on demand.
