from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import PageParams, get_app_settings, get_db, page_params, today_local
from app.config import Settings
from app.errors import ApiError, not_found, validation_error
from app.models import Company, Contact, OutreachThread
from app.models.enums import EmailStatus, OutreachStatus, RelationshipStatus
from app.schemas.common import Paginated
from app.schemas.outreach import (
    CreateOutreachMessageRequest,
    CreateOutreachThreadRequest,
    OutreachThreadDetail,
    OutreachThreadSummary,
    UpdateOutreachThreadRequest,
)
from app.services.outreach import log_message
from app.services.queries import ilike, order_by, page_envelope, paginate, parse_multi
from app.services.serializers import thread_detail, thread_summary

router = APIRouter(prefix="/outreach", tags=["outreach"])


def _get(db: Session, thread_id: int) -> OutreachThread:
    t = db.get(OutreachThread, thread_id)
    if t is None:
        raise not_found("outreach_thread", thread_id)
    return t


@router.get("/threads", response_model=Paginated[OutreachThreadSummary])
def list_threads(pp: PageParams = Depends(page_params), q: str | None = None, email_status: str | None = None,
                 relationship_status: str | None = None, contact_id: int | None = None,
                 company_id: int | None = None, next_action_due: bool | None = None, sort: str | None = None,
                 db: Session = Depends(get_db), settings: Settings = Depends(get_app_settings)) -> dict:
    stmt = (select(OutreachThread).join(Contact, OutreachThread.contact_id == Contact.id)
            .join(Company, Contact.company_id == Company.id)
            .options(selectinload(OutreachThread.contact).selectinload(Contact.company)))
    if q and q.strip():
        stmt = stmt.where(or_(ilike(Contact.full_name, q), ilike(Company.name, q), ilike(OutreachThread.subject, q),
                              ilike(OutreachThread.email_address, q)))
    if (v := parse_multi(email_status, EmailStatus, "email_status")):
        stmt = stmt.where(OutreachThread.email_status.in_(v))
    if (v := parse_multi(relationship_status, RelationshipStatus, "relationship_status")):
        stmt = stmt.where(OutreachThread.relationship_status.in_(v))
    if contact_id is not None:
        stmt = stmt.where(OutreachThread.contact_id == contact_id)
    if company_id is not None:
        stmt = stmt.where(Contact.company_id == company_id)
    if next_action_due is not None:
        today = today_local(settings)
        cond = OutreachThread.next_action_due_on <= today
        stmt = stmt.where(cond if next_action_due else or_(OutreachThread.next_action_due_on.is_(None),
                                                           OutreachThread.next_action_due_on > today))
    allowed = {"updated_at": OutreachThread.updated_at, "initial_sent_on": OutreachThread.initial_sent_on,
               "next_action_due_on": OutreachThread.next_action_due_on,
               "contact_name": func.lower(Contact.full_name), "company_name": func.lower(Company.name)}
    stmt = stmt.order_by(*order_by(sort, allowed, "-updated_at", OutreachThread.id))
    rows, total, pages = paginate(db, stmt, pp.page, pp.page_size)
    return page_envelope([thread_summary(r[0]) for r in rows], total, pp.page, pp.page_size, pages)


@router.post("/threads", status_code=201, response_model=OutreachThreadDetail)
def create_thread(body: CreateOutreachThreadRequest, db: Session = Depends(get_db)) -> dict:
    contact = db.get(Contact, body.contact_id)
    if contact is None:
        raise not_found("contact", body.contact_id)
    if str(contact.outreach_status) == OutreachStatus.do_not_contact.value:
        raise ApiError(400, "bad_request", f"{contact.full_name} is marked Do not contact.", None)
    email = body.email_address if "email_address" in body.model_fields_set else contact.professional_email
    t = OutreachThread(contact_id=contact.id, email_address=(email or None) and email.strip()[:320],
                       subject=(body.subject or None) and body.subject[:500], email_status=EmailStatus.draft,
                       relationship_status=body.relationship_status or RelationshipStatus.cold)
    db.add(t)
    db.commit()
    db.refresh(t)
    return thread_detail(db, t)


@router.get("/threads/{thread_id}", response_model=OutreachThreadDetail)
def get_thread(thread_id: int, db: Session = Depends(get_db)) -> dict:
    return thread_detail(db, _get(db, thread_id))


@router.patch("/threads/{thread_id}", response_model=OutreachThreadDetail)
def patch_thread(thread_id: int, body: UpdateOutreachThreadRequest, db: Session = Depends(get_db)) -> dict:
    t = _get(db, thread_id)
    for fld, value in body.model_dump(exclude_unset=True).items():
        if fld in ("email_status", "relationship_status") and value is None:
            raise validation_error(["body", fld], f"{fld} cannot be null.")
        if isinstance(value, str) and fld not in ("email_status", "relationship_status"):
            value = value.strip() or None
        setattr(t, fld, value)
    db.commit()
    db.refresh(t)
    return thread_detail(db, t)


@router.delete("/threads/{thread_id}", status_code=204)
def delete_thread(thread_id: int, db: Session = Depends(get_db)) -> Response:
    db.delete(_get(db, thread_id))
    db.commit()
    return Response(status_code=204)


@router.post("/threads/{thread_id}/messages", status_code=201, response_model=OutreachThreadDetail)
def create_message(thread_id: int, body: CreateOutreachMessageRequest, db: Session = Depends(get_db),
                   settings: Settings = Depends(get_app_settings)) -> dict:
    t = _get(db, thread_id)
    log_message(db, settings, t, body.kind, body.subject, body.body, body.occurred_at)
    db.commit()
    db.refresh(t)
    return thread_detail(db, t)
