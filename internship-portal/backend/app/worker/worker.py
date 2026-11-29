"""In-process research worker: persistent DB queue + daemon thread(s) (RESEARCH_ENGINE.md §10.4)."""

from __future__ import annotations

import logging
import os
import socket
import threading
import time
from datetime import timedelta
from typing import Callable

from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.db import session_scope, utcnow
from app.models import ResearchJob
from app.models.enums import JobStatus, JobStep
from app.worker.recovery import STALE_MESSAGES, fail_job, recover_jobs

log = logging.getLogger("app.worker")

FORCE_FAIL_MESSAGE = "Research failed because of an internal error. See the server log for details."


def claim_next_job(session_factory: sessionmaker[Session], worker_id: str) -> int | None:
    """Atomically move the oldest queued job to running. Safe on SQLite and Postgres."""
    for _ in range(5):
        with session_factory() as s:
            job_id = s.scalar(
                select(ResearchJob.id)
                .where(ResearchJob.status == JobStatus.queued, ResearchJob.cancel_requested.is_(False))
                .order_by(ResearchJob.created_at, ResearchJob.id).limit(1))
            if job_id is None:
                return None
            now = utcnow()
            job = s.get(ResearchJob, job_id)
            res = s.execute(
                update(ResearchJob)
                .where(ResearchJob.id == job_id, ResearchJob.status == JobStatus.queued)
                .values(status=JobStatus.running, current_step=JobStep.classify, worker_id=worker_id[:64],
                        started_at=job.started_at or now, heartbeat_at=now,
                        attempts=ResearchJob.attempts + 1, current_message="Starting", updated_at=now)
                .execution_options(synchronize_session=False))
            s.commit()
            if res.rowcount == 1:
                return job_id
    return None


def default_gateway_factory(settings: Settings):
    from app.research.client import AnthropicGateway

    if not settings.anthropic_configured:
        return None
    return AnthropicGateway(settings)


class ResearchWorker:
    def __init__(self, settings: Settings, session_factory: sessionmaker[Session],
                 gateway_factory: Callable[[Settings], object] | None = None):
        self.settings = settings
        self.session_factory = session_factory
        self.gateway_factory = gateway_factory or default_gateway_factory
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self._active: set[int] = set()  # job ids being run by this process's threads right now
        self._lock = threading.Lock()
        self._last_sweep = float("-inf")

    def start(self) -> "ResearchWorker":
        for i in range(self.settings.worker_threads):
            t = threading.Thread(target=self._loop, name=f"research-worker-{i}", daemon=True)
            t.start()
            self._threads.append(t)
        log.info("Research worker started with %d thread(s)", len(self._threads))
        return self

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        self._wake.set()
        for t in self._threads:
            t.join(timeout=timeout)

    def notify(self) -> None:
        self._wake.set()

    def is_alive(self) -> bool:
        return any(t.is_alive() for t in self._threads)

    # --- one job ---------------------------------------------------------------------------------------------
    def process_job(self, job_id: int, gateway) -> None:
        """Run a claimed job; afterwards a job still `running` is force-failed (unless the worker is stopping, in
        which case startup recovery re-queues it)."""
        from app.research import pipeline as pipeline_mod

        with self._lock:
            self._active.add(job_id)
        try:
            pipeline_mod.run_job(job_id, gateway=gateway, settings=self.settings,
                                 session_factory=self.session_factory, stop_event=self._stop)
        except Exception:  # noqa: BLE001
            log.exception("Worker crashed while running job %s", job_id)
        finally:
            with self._lock:
                self._active.discard(job_id)
        if not self._stop.is_set():
            self.ensure_terminal(job_id)

    def ensure_terminal(self, job_id: int, attempts: int = 4) -> bool:
        """Force-fail a job that run_job left `running`. Retries transient DB errors with a short backoff."""
        for attempt in range(attempts):
            try:
                with session_scope(self.session_factory) as s:
                    job = s.get(ResearchJob, job_id)
                    if job is None or str(job.status) != JobStatus.running.value:
                        return False
                    log.error("Job %s was still running after the pipeline returned; marking it failed", job_id)
                    fail_job(s, job, "internal_error", FORCE_FAIL_MESSAGE)
                    return True
            except OperationalError:
                if attempt == attempts - 1:
                    log.exception("Could not force-fail job %s; the stale-job sweep will retry", job_id)
                    return False
                time.sleep(0.2 * (2 ** attempt))
        return False

    # --- stale-job sweep ------------------------------------------------------------------------------------
    def sweep_stale_jobs(self) -> dict[str, int]:
        """Re-queue/fail `running` jobs whose heartbeat is older than JOB_STALE_AFTER_SECONDS and that no thread
        of this process is running (e.g. a thread died, or a terminal write was lost)."""
        stale = self.settings.job_stale_after_seconds
        if not stale or stale <= 0:
            return {"requeued": 0, "failed": 0}
        with self._lock:
            active = set(self._active)
        result = recover_jobs(self.session_factory, self.settings, stale_before=utcnow() - timedelta(seconds=stale),
                              exclude_ids=active, messages=STALE_MESSAGES)
        if result["requeued"]:
            self._wake.set()
        return result

    def _maybe_sweep(self) -> None:
        stale = self.settings.job_stale_after_seconds
        if not stale or stale <= 0:
            return
        interval = max(5.0, min(60.0, stale / 4))
        with self._lock:
            now = time.monotonic()
            if now - self._last_sweep < interval:
                return
            self._last_sweep = now
        try:
            self.sweep_stale_jobs()
        except Exception:  # noqa: BLE001
            log.exception("Stale-job sweep failed")

    def _loop(self) -> None:
        worker_id = f"{socket.gethostname()}:{os.getpid()}:{threading.current_thread().name}"
        gateway = None
        while not self._stop.is_set():
            self._maybe_sweep()
            try:
                job_id = claim_next_job(self.session_factory, worker_id)
            except Exception:  # noqa: BLE001
                log.exception("Could not claim a job")
                job_id = None
            if job_id is None:
                self._wake.wait(self.settings.worker_poll_seconds)
                self._wake.clear()
                continue
            try:
                if gateway is None and self.settings.anthropic_configured:
                    gateway = self.gateway_factory(self.settings)  # one client per worker thread
            except Exception:  # noqa: BLE001
                log.exception("Could not create the Anthropic client")
            self.process_job(job_id, gateway)
