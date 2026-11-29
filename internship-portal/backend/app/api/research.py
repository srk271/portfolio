from __future__ import annotations

from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import PageParams, get_app_settings, get_db, notify_worker, page_params
from app.config import Settings
from app.errors import not_found
from app.models import ResearchJob, ResearchJobEvent
from app.models.enums import InputType, JobOrigin, JobStatus
from app.research.classifier import classify_rule
from app.schemas.common import Paginated
from app.schemas.research import (
    ClassifyRequest,
    ClassifyResponse,
    CreateResearchJobsRequest,
    CreateResearchJobsResponse,
    JobEventsResponse,
    ResearchJobDetail,
    ResearchJobSummary,
)
from app.services import jobs as job_service
from app.services.queries import ilike, order_by, page_envelope, paginate, parse_multi
from app.services.serializers import classification_out, event_out, job_detail, job_summary

router = APIRouter(prefix="/research", tags=["research"])


def _get_job(db: Session, job_id: int) -> ResearchJob:
    job = db.get(ResearchJob, job_id)
    if job is None:
        raise not_found("research_job", job_id)
    return job


@router.post("/classify", response_model=ClassifyResponse)
def classify(body: ClassifyRequest) -> dict:
    lines = []
    for i, raw in enumerate(body.text.split("\n")[:50]):
        text = raw.strip()
        if not text:
            continue
        rule = classify_rule(text[:2000])
        lines.append({"line_number": i + 1, "text": text, "input_type": rule.input_type,
                      "candidates": rule.candidates, "extracted": classification_out(rule.extracted)})
    return {"lines": lines}


@router.post("/jobs", status_code=202, response_model=CreateResearchJobsResponse)
def create_jobs(body: CreateResearchJobsRequest, request: Request, db: Session = Depends(get_db),
                settings: Settings = Depends(get_app_settings)) -> dict:
    batch_id, jobs, skipped = job_service.submit_text(db, settings, body.text)
    if jobs:
        notify_worker(request)
    for j in jobs:
        db.refresh(j)
    return {"batch_id": batch_id, "jobs": [job_summary(j) for j in jobs],
            "skipped": [{"line_number": s.line_number, "text": s.text, "reason": s.reason,
                         "existing_job_id": s.existing_job_id} for s in skipped]}


@router.get("/jobs", response_model=Paginated[ResearchJobSummary])
def list_jobs(pp: PageParams = Depends(page_params), sort: str | None = None, q: str | None = None,
              status: str | None = None, batch_id: str | None = None, origin: str | None = None,
              input_type: str | None = None, created_from: date | None = None, created_to: date | None = None,
              db: Session = Depends(get_db), settings: Settings = Depends(get_app_settings)) -> dict:
    stmt = select(ResearchJob).options(selectinload(ResearchJob.target_company))
    if q and q.strip():
        stmt = stmt.where(or_(ilike(ResearchJob.input_text, q), ilike(ResearchJob.summary, q)))
    if (v := parse_multi(status, JobStatus, "status")):
        stmt = stmt.where(ResearchJob.status.in_(v))
    if batch_id:
        stmt = stmt.where(ResearchJob.batch_id == batch_id)
    if (v := parse_multi(origin, JobOrigin, "origin")):
        stmt = stmt.where(ResearchJob.origin.in_(v))
    if (v := parse_multi(input_type, InputType, "input_type")):
        stmt = stmt.where(ResearchJob.input_type.in_(v))
    if created_from:
        stmt = stmt.where(ResearchJob.created_at >= datetime.combine(created_from, time.min, settings.tz))
    if created_to:
        stmt = stmt.where(ResearchJob.created_at < datetime.combine(created_to + timedelta(days=1), time.min,
                                                                    settings.tz))
    allowed = {"created_at": ResearchJob.created_at, "finished_at": ResearchJob.finished_at,
               "status": ResearchJob.status}
    stmt = stmt.order_by(*order_by(sort, allowed, "-created_at", ResearchJob.id))
    rows, total, pages = paginate(db, stmt, pp.page, pp.page_size)
    return page_envelope([job_summary(r[0]) for r in rows], total, pp.page, pp.page_size, pages)


@router.get("/jobs/{job_id}", response_model=ResearchJobDetail)
def get_job(job_id: int, db: Session = Depends(get_db)) -> dict:
    return job_detail(db, _get_job(db, job_id))


@router.get("/jobs/{job_id}/events", response_model=JobEventsResponse)
def get_job_events(job_id: int, after_id: int = Query(0, ge=0), db: Session = Depends(get_db)) -> dict:
    _get_job(db, job_id)
    events = db.scalars(select(ResearchJobEvent).where(ResearchJobEvent.job_id == job_id,
                                                       ResearchJobEvent.id > after_id)
                        .order_by(ResearchJobEvent.id).limit(100)).all()
    return {"items": [event_out(e) for e in events]}


@router.post("/jobs/{job_id}/cancel", status_code=202, response_model=ResearchJobSummary)
def cancel_job(job_id: int, db: Session = Depends(get_db)) -> dict:
    job = job_service.cancel_job(db, _get_job(db, job_id))
    return job_summary(job)


@router.post("/jobs/{job_id}/retry", status_code=202, response_model=ResearchJobSummary)
def retry_job(job_id: int, request: Request, db: Session = Depends(get_db),
              settings: Settings = Depends(get_app_settings)) -> dict:
    new = job_service.retry_job(db, settings, _get_job(db, job_id))
    notify_worker(request)
    db.refresh(new)
    return job_summary(new)
