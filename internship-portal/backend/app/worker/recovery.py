"""Startup recovery: interrupted `running` jobs are re-queued (or failed after JOB_MAX_ATTEMPTS)."""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.db import session_scope, utcnow
from app.models import ResearchJob, ResearchJobEvent, ResearchQueueItem
from app.models.enums import ActivityKind, EventLevel, JobStatus, JobStep, QueueStatus
from app.services.activity import log_activity

log = logging.getLogger("app.worker.recovery")


def recover_interrupted_jobs(session_factory: sessionmaker[Session], settings: Settings) -> dict[str, int]:
    requeued = failed = 0
    with session_scope(session_factory) as s:
        jobs = s.scalars(select(ResearchJob).where(ResearchJob.status == JobStatus.running)).all()
        for job in jobs:
            if job.attempts < settings.job_max_attempts:
                job.status = JobStatus.queued
                job.worker_id = None
                job.current_step = JobStep.queued
                job.progress_percent = 0
                job.current_message = "Re-queued after server restart"
                s.add(ResearchJobEvent(job_id=job.id, level=EventLevel.warning, step=JobStep.queued,
                                       message="Re-queued after server restart"))
                log_activity(s, ActivityKind.job_requeued, f"Re-queued after server restart: {job.input_text[:200]}",
                             job_id=job.id)
                requeued += 1
            else:
                job.status = JobStatus.failed
                job.error_code = "interrupted"
                job.error_message = "The server restarted while this job was running, too many times. Retry it."
                job.current_message = job.error_message
                job.finished_at = utcnow()
                s.add(ResearchJobEvent(job_id=job.id, level=EventLevel.error, step=JobStep.finalize,
                                       message="Failed: interrupted by server restarts"))
                if job.queue_item_id:
                    item = s.get(ResearchQueueItem, job.queue_item_id)
                    if item is not None and str(item.status) == QueueStatus.queued.value:
                        item.status = QueueStatus.pending
                log_activity(s, ActivityKind.job_finished, f"{job.input_text[:200]} — Failed: interrupted",
                             job_id=job.id)
                failed += 1
    if requeued or failed:
        log.info("Recovered interrupted jobs: %d re-queued, %d failed", requeued, failed)
    return {"requeued": requeued, "failed": failed}
