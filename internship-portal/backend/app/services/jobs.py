"""Job submission rules (API.md §6), retry, cancel, re-research, queue runs, daily limits."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import utcnow
from app.errors import ApiError, anthropic_not_configured, validation_error
from app.models import Company, ResearchJob, ResearchQueueItem
from app.models.enums import (
    ACTIVE_JOB_STATUSES,
    ActivityKind,
    ClassificationMethod,
    InputType,
    JobOrigin,
    JobStatus,
    JobStep,
    QueueStatus,
    ResearchMode,
)
from app.research.classifier import classify_rule, empty_classification, provisional
from app.research.context import today_bounds_utc, todays_cost
from app.schemas.common import _iso_z
from app.services.activity import log_activity
from app.services.normalize import normalize_input_text

MAX_LINE = 2000


@dataclass
class Skipped:
    line_number: int
    text: str
    reason: str
    existing_job_id: int | None = None


def require_key(settings: Settings) -> None:
    if not settings.anthropic_configured:
        raise anthropic_not_configured()


def check_daily_limits(session: Session, settings: Settings, new_jobs: int) -> None:
    start, end = today_bounds_utc(settings)
    resets_at = _iso_z(end)
    limit = settings.research_daily_job_limit
    if limit and limit > 0 and new_jobs > 0:
        count = session.scalar(select(func.count(ResearchJob.id)).where(
            ResearchJob.created_at >= start, ResearchJob.created_at < end)) or 0
        if count + new_jobs > limit:
            raise ApiError(429, "daily_limit_reached",
                           f"The daily research job limit ({limit}) has been reached. It resets at midnight "
                           f"({settings.app_timezone}).",
                           {"limit": "jobs", "value": limit, "resets_at": resets_at})
    cost_limit = settings.research_daily_cost_limit_usd
    if cost_limit and cost_limit > 0 and todays_cost(session, settings) >= cost_limit:
        raise ApiError(429, "daily_limit_reached",
                       f"Today's estimated research spend reached the limit (${cost_limit:g}). It resets at midnight "
                       f"({settings.app_timezone}).",
                       {"limit": "cost", "value": cost_limit, "resets_at": resets_at})


def active_job_for_input(session: Session, normalized: str) -> ResearchJob | None:
    return session.scalars(select(ResearchJob).where(ResearchJob.normalized_input == normalized,
                                                     ResearchJob.status.in_(ACTIVE_JOB_STATUSES))
                           .order_by(ResearchJob.id)).first()


def active_job_for_company(session: Session, company_id: int) -> ResearchJob | None:
    return session.scalars(select(ResearchJob).where(ResearchJob.target_company_id == company_id,
                                                     ResearchJob.status.in_(ACTIVE_JOB_STATUSES))
                           .order_by(ResearchJob.id)).first()


def create_job(session: Session, *, input_text: str, input_type: str, classification: dict, mode: str,
               origin: JobOrigin, batch_id: str, method: str = ClassificationMethod.rule.value,
               target_company_id: int | None = None, queue_item_id: int | None = None) -> ResearchJob:
    job = ResearchJob(
        batch_id=batch_id, input_text=input_text[:MAX_LINE], normalized_input=normalize_input_text(input_text),
        input_type=InputType(input_type), classification_method=ClassificationMethod(method),
        classification=classification, mode=ResearchMode(mode), origin=origin,
        target_company_id=target_company_id, queue_item_id=queue_item_id, status=JobStatus.queued,
        current_step=JobStep.queued, progress_percent=0, current_message="Waiting in queue", created_at=utcnow(),
    )
    session.add(job)
    session.flush()
    log_activity(session, ActivityKind.job_submitted, f"Submitted research: {input_text[:200]}", job_id=job.id)
    return job


def submit_text(session: Session, settings: Settings, text: str) -> tuple[str, list[ResearchJob], list[Skipped]]:
    require_key(settings)
    lines = [(i + 1, raw.strip()) for i, raw in enumerate((text or "").split("\n"))]
    non_blank = [(n, t) for n, t in lines if t]
    if not non_blank:
        raise validation_error(["body", "text"], "Enter at least one input (one per line).")
    skipped: list[Skipped] = []
    accepted: list[tuple[int, str, str]] = []
    seen: set[str] = set()
    for idx, (n, t) in enumerate(non_blank):
        if idx >= settings.research_max_inputs_per_batch:
            skipped.append(Skipped(n, t[:300], "over_limit"))
            continue
        if len(t) > MAX_LINE:
            skipped.append(Skipped(n, t[:300], "too_long"))
            continue
        norm = normalize_input_text(t)
        if norm in seen:
            skipped.append(Skipped(n, t, "duplicate_in_batch"))
            continue
        seen.add(norm)
        existing = active_job_for_input(session, norm)
        if existing is not None:
            skipped.append(Skipped(n, t, "already_active", existing.id))
            continue
        accepted.append((n, t, norm))
    check_daily_limits(session, settings, len(accepted))
    batch_id = str(uuid.uuid4())
    jobs = []
    for _n, t, _norm in accepted:
        input_type, classification, mode = provisional(classify_rule(t))
        jobs.append(create_job(session, input_text=t, input_type=input_type, classification=classification, mode=mode,
                               origin=JobOrigin.user, batch_id=batch_id))
    session.commit()
    skipped.sort(key=lambda s: s.line_number)
    return batch_id, jobs, skipped


def cancel_job(session: Session, job: ResearchJob) -> ResearchJob:
    """Conditional updates, so a worker that claims the job concurrently is never overwritten: a queued job is
    cancelled only `WHERE status='queued'`; if the worker won the race, the running job gets cancel_requested."""
    now = utcnow()
    done = session.execute(
        update(ResearchJob).where(ResearchJob.id == job.id, ResearchJob.status == JobStatus.queued)
        .values(status=JobStatus.cancelled, finished_at=now, current_message="Cancelled", updated_at=now)
        .execution_options(synchronize_session=False)).rowcount
    if done == 1:
        if job.queue_item_id:
            item = session.get(ResearchQueueItem, job.queue_item_id)
            if item is not None and str(item.status) == QueueStatus.queued.value:
                item.status = QueueStatus.pending
        log_activity(session, ActivityKind.job_cancelled, f"Cancelled research: {job.input_text[:200]}", job_id=job.id)
    else:
        done = session.execute(
            update(ResearchJob).where(ResearchJob.id == job.id, ResearchJob.status == JobStatus.running)
            .values(cancel_requested=True, current_message="Cancelling…", updated_at=now)
            .execution_options(synchronize_session=False)).rowcount
    if done != 1:
        session.rollback()
        session.refresh(job)
        status = str(job.status)
        raise ApiError(409, "job_not_cancellable", f"Job {job.id} has already finished ({status}).",
                       {"status": status})
    session.commit()
    session.refresh(job)
    return job


def retry_job(session: Session, settings: Settings, job: ResearchJob) -> ResearchJob:
    status = str(job.status)
    if status not in (JobStatus.failed.value, JobStatus.cancelled.value, JobStatus.partial.value):
        raise ApiError(409, "job_not_retryable", f"Job {job.id} cannot be retried while {status}.", {"status": status})
    require_key(settings)
    check_daily_limits(session, settings, 1)
    new = create_job(session, input_text=job.input_text, input_type=str(job.input_type),
                     classification=dict(job.classification or {}), mode=str(job.mode), origin=JobOrigin.rerun,
                     batch_id=str(uuid.uuid4()), method=str(job.classification_method),
                     target_company_id=job.target_company_id)
    session.commit()
    return new


def _company_job_fields(company: Company, input_text: str) -> tuple[str, dict]:
    classification = empty_classification()
    if company.website and input_text == company.website:
        classification["url"] = company.website
        classification["company_name"] = company.name
        return InputType.company_website.value, classification
    classification["company_name"] = company.name
    return InputType.company_name.value, classification


def _ensure_no_active(session: Session, company_id: int) -> None:
    active = active_job_for_company(session, company_id)
    if active is not None:
        raise ApiError(409, "research_already_active", "Research for this company is already queued or running.",
                       {"job_id": active.id})


def rerun_company(session: Session, settings: Settings, company: Company) -> ResearchJob:
    require_key(settings)
    _ensure_no_active(session, company.id)
    check_daily_limits(session, settings, 1)
    input_text = company.website or company.name
    input_type, classification = _company_job_fields(company, input_text)
    job = create_job(session, input_text=input_text, input_type=input_type, classification=classification,
                     mode=ResearchMode.target.value, origin=JobOrigin.rerun, batch_id=str(uuid.uuid4()),
                     target_company_id=company.id)
    session.commit()
    return job


def run_queue_item(session: Session, settings: Settings, item: ResearchQueueItem) -> ResearchJob:
    require_key(settings)
    if str(item.status) != QueueStatus.pending.value:
        raise ApiError(409, "queue_item_not_pending", f"Queue item {item.id} is {item.status}, not pending.",
                       {"status": str(item.status)})
    _ensure_no_active(session, item.company_id)
    check_daily_limits(session, settings, 1)
    company = item.company
    input_type, classification = _company_job_fields(company, item.input_text)
    if input_type == InputType.company_name.value and item.input_text != company.name:
        rule = classify_rule(item.input_text)
        if rule.input_type == InputType.company_website.value:
            input_type, classification = rule.input_type, {**empty_classification(), **rule.extracted,
                                                           "company_name": company.name}
    job = create_job(session, input_text=item.input_text, input_type=input_type, classification=classification,
                     mode=ResearchMode.target.value, origin=JobOrigin.queue, batch_id=str(uuid.uuid4()),
                     target_company_id=item.company_id, queue_item_id=item.id)
    item.status = QueueStatus.queued
    item.job_id = job.id
    log_activity(session, ActivityKind.queue_item_run, f"Started queued research for {company.name}",
                 entity_type="company", entity_id=company.id, job_id=job.id)
    session.commit()
    return job


def dismiss_queue_item(session: Session, item: ResearchQueueItem) -> ResearchQueueItem:
    if str(item.status) != QueueStatus.pending.value:
        raise ApiError(409, "queue_item_not_pending", f"Queue item {item.id} is {item.status}, not pending.",
                       {"status": str(item.status)})
    item.status = QueueStatus.dismissed
    log_activity(session, ActivityKind.queue_item_dismissed, f"Dismissed queued research for {item.company.name}",
                 entity_type="company", entity_id=item.company_id)
    session.commit()
    return item
