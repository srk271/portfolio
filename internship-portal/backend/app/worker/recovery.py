"""Recovery of jobs left `running`: at startup (interrupted by a restart) and by the worker's periodic sweep
(heartbeat older than JOB_STALE_AFTER_SECONDS). Re-queued while attempts remain, otherwise failed."""

from __future__ import annotations

import logging
from collections.abc import Collection
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.db import session_scope, utcnow
from app.models import ResearchJob, ResearchJobEvent, ResearchQueueItem
from app.models.enums import ActivityKind, EventLevel, JobStatus, JobStep, QueueStatus
from app.services.activity import log_activity

log = logging.getLogger("app.worker.recovery")

RESTART_MESSAGES = ("Re-queued after server restart",
                    "The server restarted while this job was running, too many times. Retry it.",
                    "interrupted by server restarts")
STALE_MESSAGES = ("Re-queued: the job stopped reporting progress",
                  "The job stopped reporting progress, too many times. Retry it.",
                  "stopped reporting progress")


def fail_job(s: Session, job: ResearchJob, code: str, message: str, event: str | None = None) -> None:
    """Move a job to `failed` (terminal), reverting its queue item. Caller commits."""
    job.status = JobStatus.failed
    job.error_code = code
    job.error_message = message
    job.current_message = message[:500]
    job.finished_at = utcnow()
    job.heartbeat_at = utcnow()
    s.add(ResearchJobEvent(job_id=job.id, level=EventLevel.error, step=JobStep.finalize,
                           message=f"Failed: {event or message}"[:1000]))
    if job.queue_item_id:
        item = s.get(ResearchQueueItem, job.queue_item_id)
        if item is not None and str(item.status) == QueueStatus.queued.value:
            item.status = QueueStatus.pending
    log_activity(s, ActivityKind.job_finished, f"{job.input_text[:200]} — Failed: {event or message}"[:1000],
                 job_id=job.id)


def _last_seen(job: ResearchJob) -> datetime | None:
    return job.heartbeat_at or job.started_at or job.created_at


def recover_jobs(session_factory: sessionmaker[Session], settings: Settings, *, stale_before: datetime | None = None,
                 exclude_ids: Collection[int] = (), messages: tuple[str, str, str] = RESTART_MESSAGES
                 ) -> dict[str, int]:
    """Re-queue (attempts left) or fail every `running` job, optionally only those last seen before `stale_before`
    and not in `exclude_ids` (jobs this process is actively running)."""
    requeue_msg, fail_msg, fail_event = messages
    requeued = failed = 0
    with session_scope(session_factory) as s:
        jobs = s.scalars(select(ResearchJob).where(ResearchJob.status == JobStatus.running)).all()
        for job in jobs:
            if job.id in exclude_ids:
                continue
            if stale_before is not None:
                seen = _last_seen(job)
                if seen is not None and seen >= stale_before:
                    continue
            if job.attempts < settings.job_max_attempts:
                job.status = JobStatus.queued
                job.worker_id = None
                job.current_step = JobStep.queued
                job.progress_percent = 0
                job.current_message = requeue_msg
                s.add(ResearchJobEvent(job_id=job.id, level=EventLevel.warning, step=JobStep.queued,
                                       message=requeue_msg))
                log_activity(s, ActivityKind.job_requeued, f"{requeue_msg}: {job.input_text[:200]}"[:1000],
                             job_id=job.id)
                requeued += 1
            else:
                fail_job(s, job, "interrupted", fail_msg, fail_event)
                failed += 1
    if requeued or failed:
        log.info("Recovered running jobs: %d re-queued, %d failed", requeued, failed)
    return {"requeued": requeued, "failed": failed}


def recover_interrupted_jobs(session_factory: sessionmaker[Session], settings: Settings) -> dict[str, int]:
    return recover_jobs(session_factory, settings)
