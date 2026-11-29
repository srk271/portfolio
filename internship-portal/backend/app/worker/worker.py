"""In-process research worker: persistent DB queue + daemon thread(s) (RESEARCH_ENGINE.md §10.4)."""

from __future__ import annotations

import logging
import os
import socket
import threading
from typing import Callable

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.db import utcnow
from app.models import ResearchJob
from app.models.enums import JobStatus, JobStep

log = logging.getLogger("app.worker")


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

    def _loop(self) -> None:
        from app.research.pipeline import run_job

        worker_id = f"{socket.gethostname()}:{os.getpid()}:{threading.current_thread().name}"
        gateway = None
        while not self._stop.is_set():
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
                run_job(job_id, gateway=gateway, settings=self.settings, session_factory=self.session_factory,
                        stop_event=self._stop)
            except Exception:  # noqa: BLE001
                log.exception("Worker crashed while running job %s", job_id)
