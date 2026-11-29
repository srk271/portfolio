from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import PageParams, activity_page_params, get_app_settings, get_db, notify_worker, page_params
from app.config import Settings
from app.errors import not_found
from app.models import ActivityLog, ResearchQueueItem
from app.models.enums import ActivityKind, QueueStatus
from app.schemas.automation import ActivityEntry, QueueItem, RunQueueItemResponse
from app.schemas.common import Paginated
from app.services import jobs as job_service
from app.services.queries import order_by, page_envelope, paginate, parse_multi
from app.services.serializers import activity_out, job_summary, queue_item

router = APIRouter(prefix="/automation", tags=["automation"])


def _get(db: Session, item_id: int) -> ResearchQueueItem:
    item = db.get(ResearchQueueItem, item_id)
    if item is None:
        raise not_found("queue_item", item_id)
    return item


@router.get("/queue", response_model=Paginated[QueueItem])
def list_queue(pp: PageParams = Depends(page_params), status: str | None = "pending,queued", sort: str | None = None,
               db: Session = Depends(get_db)) -> dict:
    stmt = select(ResearchQueueItem).options(selectinload(ResearchQueueItem.company),
                                             selectinload(ResearchQueueItem.job))
    if (v := parse_multi(status, QueueStatus, "status")):
        stmt = stmt.where(ResearchQueueItem.status.in_(v))
    stmt = stmt.order_by(*order_by(sort, {"created_at": ResearchQueueItem.created_at}, "-created_at",
                                   ResearchQueueItem.id))
    rows, total, pages = paginate(db, stmt, pp.page, pp.page_size)
    return page_envelope([queue_item(r[0]) for r in rows], total, pp.page, pp.page_size, pages)


@router.post("/queue/{item_id}/run", status_code=202, response_model=RunQueueItemResponse)
def run_queue_item(item_id: int, request: Request, db: Session = Depends(get_db),
                   settings: Settings = Depends(get_app_settings)) -> dict:
    item = _get(db, item_id)
    job = job_service.run_queue_item(db, settings, item)
    notify_worker(request)
    db.refresh(item)
    db.refresh(job)
    return {"queue_item": queue_item(item), "job": job_summary(job)}


@router.post("/queue/{item_id}/dismiss", response_model=QueueItem)
def dismiss_queue_item(item_id: int, db: Session = Depends(get_db)) -> dict:
    item = job_service.dismiss_queue_item(db, _get(db, item_id))
    db.refresh(item)
    return queue_item(item)


@router.get("/activity", response_model=Paginated[ActivityEntry])
def list_activity(pp: PageParams = Depends(activity_page_params), kind: str | None = None,
                  db: Session = Depends(get_db)) -> dict:
    stmt = select(ActivityLog)
    if (v := parse_multi(kind, ActivityKind, "kind")):
        stmt = stmt.where(ActivityLog.kind.in_(v))
    stmt = stmt.order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
    rows, total, pages = paginate(db, stmt, pp.page, pp.page_size)
    return page_envelope([activity_out(r[0]) for r in rows], total, pp.page, pp.page_size, pages)
