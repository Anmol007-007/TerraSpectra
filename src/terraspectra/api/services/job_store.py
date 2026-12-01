"""Job persistence interfaces, in-memory/SQLite stores, and worker pool executor."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from abc import ABC, abstractmethod
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from terraspectra.api.schemas import PredictRequest, PredictResultResponse
from terraspectra.core.schemas import JobStatus, SceneMetadata

VALID_TRANSITIONS: dict[JobStatus, frozenset[JobStatus]] = {
    JobStatus.QUEUED: frozenset({JobStatus.RUNNING, JobStatus.CANCELLED, JobStatus.FAILED}),
    JobStatus.RUNNING: frozenset({JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED}),
    JobStatus.SUCCEEDED: frozenset(),
    JobStatus.FAILED: frozenset(),
    JobStatus.CANCELLED: frozenset(),
}

TERMINAL_STATUSES: frozenset[JobStatus] = frozenset(
    {JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED}
)


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def parse_iso_timestamp(ts: str) -> float:
    """Parse an ISO-8601 timestamp string to POSIX epoch seconds."""
    return datetime.fromisoformat(ts).timestamp()


class InvalidJobTransitionError(ValueError):
    """Raised when an invalid job status transition is attempted."""


@dataclass
class JobRecord:
    """Mutable job state record stored in a JobStore."""

    job_id: str
    req: PredictRequest
    scene: SceneMetadata
    status: JobStatus = JobStatus.QUEUED
    progress: float = 0.0
    tiles_total: int = 0
    tiles_completed: int = 0
    tiles_failed: int = 0
    current_stage: str = "queued"
    created_at: str = field(default_factory=utc_now_iso)
    started_at: str | None = None
    completed_at: str | None = None
    error: str | None = None
    result: PredictResultResponse | None = None


def can_transition(current: JobStatus, target: JobStatus) -> bool:
    """Return True if transitioning from ``current`` to ``target`` is valid."""
    return target in VALID_TRANSITIONS.get(current, frozenset())


class JobStore(ABC):
    """Abstract persistence interface for asynchronous prediction jobs."""

    @abstractmethod
    def create(self, record: JobRecord) -> None:
        """Persist a newly created job record."""

    @abstractmethod
    def get(self, job_id: str) -> JobRecord | None:
        """Retrieve a job record by ID, or None if not found."""

    @abstractmethod
    def update(self, record: JobRecord) -> None:
        """Persist updated fields of an existing job record."""

    @abstractmethod
    def list_jobs(
        self,
        status: JobStatus | None = None,
        limit: int = 100,
    ) -> list[JobRecord]:
        """List stored jobs, optionally filtered by status."""

    @abstractmethod
    def delete(self, job_id: str) -> bool:
        """Delete a job record by ID. Returns True if a record was removed."""

    @abstractmethod
    def cleanup_finished(
        self,
        max_age_seconds: float = 3600.0,
        max_entries: int | None = None,
    ) -> int:
        """Remove finished (terminal) jobs older than ``max_age_seconds`` or exceeding ``max_entries``."""


class InMemoryJobStore(JobStore):
    """Thread-safe in-memory JobStore implementation."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._jobs: dict[str, JobRecord] = {}

    def create(self, record: JobRecord) -> None:
        with self._lock:
            self._jobs[record.job_id] = record

    def get(self, job_id: str) -> JobRecord | None:
        with self._lock:
            return self._jobs.get(job_id)

    def update(self, record: JobRecord) -> None:
        with self._lock:
            self._jobs[record.job_id] = record

    def list_jobs(
        self,
        status: JobStatus | None = None,
        limit: int = 100,
    ) -> list[JobRecord]:
        with self._lock:
            items = list(self._jobs.values())
            if status is not None:
                items = [j for j in items if j.status == status]
            items.sort(key=lambda j: j.created_at, reverse=True)
            return items[:limit]

    def delete(self, job_id: str) -> bool:
        with self._lock:
            return self._jobs.pop(job_id, None) is not None

    def cleanup_finished(
        self,
        max_age_seconds: float = 3600.0,
        max_entries: int | None = None,
    ) -> int:
        now = time.time()
        removed = 0
        with self._lock:
            expired_ids: list[str] = []
            for jid, rec in self._jobs.items():
                if rec.status not in TERMINAL_STATUSES:
                    continue
                ref_ts = rec.completed_at or rec.created_at
                try:
                    age = now - parse_iso_timestamp(ref_ts)
                except ValueError:
                    age = max_age_seconds + 1.0
                if age >= max_age_seconds:
                    expired_ids.append(jid)

            for jid in expired_ids:
                self._jobs.pop(jid, None)
                removed += 1

            if max_entries is not None and len(self._jobs) > max_entries:
                finished = [
                    rec
                    for rec in self._jobs.values()
                    if rec.status in TERMINAL_STATUSES
                ]
                finished.sort(key=lambda r: r.completed_at or r.created_at)
                excess = len(self._jobs) - max_entries
                for rec in finished[:excess]:
                    self._jobs.pop(rec.job_id, None)
                    removed += 1
        return removed


class SQLiteJobStore(JobStore):
    """Thread-safe SQLite-backed JobStore for persistent job tracking."""

    def __init__(self, db_path: Path | str) -> None:
        self._db_path = Path(db_path)
        if str(self._db_path) != ":memory:":
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    scene_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    progress REAL NOT NULL,
                    tiles_total INTEGER NOT NULL,
                    tiles_completed INTEGER NOT NULL,
                    tiles_failed INTEGER NOT NULL,
                    current_stage TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    started_at TEXT,
                    completed_at TEXT,
                    error TEXT,
                    req_json TEXT NOT NULL,
                    scene_json TEXT NOT NULL,
                    result_json TEXT
                )
                """
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)"
            )
            self._conn.commit()

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> JobRecord:
        req = PredictRequest.model_validate_json(row["req_json"])
        scene = SceneMetadata.model_validate_json(row["scene_json"])
        result = (
            PredictResultResponse.model_validate_json(row["result_json"])
            if row["result_json"] is not None
            else None
        )
        return JobRecord(
            job_id=row["job_id"],
            req=req,
            scene=scene,
            status=JobStatus(row["status"]),
            progress=float(row["progress"]),
            tiles_total=int(row["tiles_total"]),
            tiles_completed=int(row["tiles_completed"]),
            tiles_failed=int(row["tiles_failed"]),
            current_stage=row["current_stage"],
            created_at=row["created_at"],
            started_at=row["started_at"],
            completed_at=row["completed_at"],
            error=row["error"],
            result=result,
        )

    def create(self, record: JobRecord) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO jobs (
                    job_id, scene_id, status, progress,
                    tiles_total, tiles_completed, tiles_failed, current_stage,
                    created_at, started_at, completed_at, error,
                    req_json, scene_json, result_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.job_id,
                    record.scene.scene_id,
                    record.status.value,
                    record.progress,
                    record.tiles_total,
                    record.tiles_completed,
                    record.tiles_failed,
                    record.current_stage,
                    record.created_at,
                    record.started_at,
                    record.completed_at,
                    record.error,
                    record.req.model_dump_json(),
                    record.scene.model_dump_json(),
                    record.result.model_dump_json() if record.result is not None else None,
                ),
            )
            self._conn.commit()

    def get(self, job_id: str) -> JobRecord | None:
        with self._lock:
            cur = self._conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,))
            row = cur.fetchone()
            return self._row_to_record(row) if row is not None else None

    def update(self, record: JobRecord) -> None:
        with self._lock:
            self._conn.execute(
                """
                UPDATE jobs SET
                    status = ?,
                    progress = ?,
                    tiles_total = ?,
                    tiles_completed = ?,
                    tiles_failed = ?,
                    current_stage = ?,
                    started_at = ?,
                    completed_at = ?,
                    error = ?,
                    result_json = ?
                WHERE job_id = ?
                """,
                (
                    record.status.value,
                    record.progress,
                    record.tiles_total,
                    record.tiles_completed,
                    record.tiles_failed,
                    record.current_stage,
                    record.started_at,
                    record.completed_at,
                    record.error,
                    record.result.model_dump_json() if record.result is not None else None,
                    record.job_id,
                ),
            )
            self._conn.commit()

    def list_jobs(
        self,
        status: JobStatus | None = None,
        limit: int = 100,
    ) -> list[JobRecord]:
        with self._lock:
            if status is not None:
                cur = self._conn.execute(
                    "SELECT * FROM jobs WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                    (status.value, limit),
                )
            else:
                cur = self._conn.execute(
                    "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                )
            return [self._row_to_record(row) for row in cur.fetchall()]

    def delete(self, job_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM jobs WHERE job_id = ?", (job_id,))
            self._conn.commit()
            return cur.rowcount > 0

    def cleanup_finished(
        self,
        max_age_seconds: float = 3600.0,
        max_entries: int | None = None,
    ) -> int:
        now = time.time()
        removed = 0
        terminal_vals = tuple(s.value for s in TERMINAL_STATUSES)
        placeholders = ",".join("?" for _ in terminal_vals)
        with self._lock:
            cur = self._conn.execute(
                f"SELECT job_id, created_at, completed_at FROM jobs WHERE status IN ({placeholders})",
                terminal_vals,
            )
            expired: list[str] = []
            for row in cur.fetchall():
                ref_ts = row["completed_at"] or row["created_at"]
                try:
                    age = now - parse_iso_timestamp(ref_ts)
                except ValueError:
                    age = max_age_seconds + 1.0
                if age >= max_age_seconds:
                    expired.append(row["job_id"])

            if expired:
                exp_placeholders = ",".join("?" for _ in expired)
                del_cur = self._conn.execute(
                    f"DELETE FROM jobs WHERE job_id IN ({exp_placeholders})",
                    expired,
                )
                removed += del_cur.rowcount

            if max_entries is not None:
                total_cur = self._conn.execute("SELECT COUNT(*) FROM jobs")
                total_count = int(total_cur.fetchone()[0])
                if total_count > max_entries:
                    excess = total_count - max_entries
                    fin_cur = self._conn.execute(
                        f"SELECT job_id FROM jobs WHERE status IN ({placeholders}) "
                        "ORDER BY COALESCE(completed_at, created_at) ASC LIMIT ?",
                        (*terminal_vals, excess),
                    )
                    excess_ids = [r["job_id"] for r in fin_cur.fetchall()]
                    if excess_ids:
                        ex_ph = ",".join("?" for _ in excess_ids)
                        del_cur = self._conn.execute(
                            f"DELETE FROM jobs WHERE job_id IN ({ex_ph})",
                            excess_ids,
                        )
                        removed += del_cur.rowcount

            self._conn.commit()
        return removed

    def close(self) -> None:
        """Close underlying SQLite connection."""
        with self._lock:
            self._conn.close()


class WorkerPoolExecutor:
    """Managed ThreadPoolExecutor tracking active job futures and timeouts."""

    def __init__(self, max_workers: int = 2, thread_name_prefix: str = "ts-job") -> None:
        self._max_workers = max(1, max_workers)
        self._prefix = thread_name_prefix
        self._lock = threading.RLock()
        self._executor = ThreadPoolExecutor(
            max_workers=self._max_workers,
            thread_name_prefix=self._prefix,
        )
        self._futures: dict[str, Future[Any]] = {}

    def _ensure_pool(self) -> ThreadPoolExecutor:
        with self._lock:
            if getattr(self._executor, "_shutdown", False):
                self._executor = ThreadPoolExecutor(
                    max_workers=self._max_workers,
                    thread_name_prefix=self._prefix,
                )
            return self._executor

    def submit(
        self,
        job_id: str,
        fn: Callable[..., Any],
        *args: Any,
        **kwargs: Any,
    ) -> Future[Any]:
        """Submit a background job callable and track its Future."""
        pool = self._ensure_pool()
        future = pool.submit(fn, *args, **kwargs)

        def _cleanup(_f: Future[Any]) -> None:
            with self._lock:
                self._futures.pop(job_id, None)

        with self._lock:
            self._futures[job_id] = future
        future.add_done_callback(_cleanup)
        return future

    def cancel(self, job_id: str) -> bool:
        """Attempt to cancel a queued job future if it has not started running."""
        with self._lock:
            future = self._futures.get(job_id)
            if future is None:
                return False
            return future.cancel()

    def active_count(self) -> int:
        """Return count of currently tracked (pending or running) futures."""
        with self._lock:
            return sum(1 for f in self._futures.values() if not f.done())

    def shutdown(self, wait: bool = False) -> None:
        """Shut down the worker pool."""
        with self._lock:
            self._executor.shutdown(wait=wait)
            self._futures.clear()
