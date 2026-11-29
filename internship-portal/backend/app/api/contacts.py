from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.companies import history_page
from app.api.deps import PageParams, get_app_settings, get_db, page_params, today_local
from app.config import Settings
from app.errors import ApiError, not_found, validation_error
from app.models import Company, Contact
from app.models.enums import (
    ActivityKind,
    ChangeSource,
    EntityType,
    OutreachPriority,
    OutreachStatus,
    RoleCategory,
    VerificationStatus,
)
from app.models.labels import OUTREACH_STATUS_LABELS
from app.schemas.common import FieldChangeOut, Paginated
from app.schemas.contacts import ContactDetail, ContactFacets, ContactSummary, ContactUpdate
from app.services.activity import log_activity
from app.services.merge import set_field, unlock_fields
from app.services.normalize import canonical_linkedin_profile_url, linkedin_profile_slug
from app.services.queries import ilike, order_by, page_envelope, paginate, parse_multi
from app.services.records import delete_entity
from app.services.scoring import recompute_company_priority, recompute_top_contacts
from app.services.serializers import contact_detail, contact_summary

router = APIRouter(prefix="/contacts", tags=["contacts"])

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _get(db: Session, contact_id: int) -> Contact:
    c = db.get(Contact, contact_id)
    if c is None:
        raise not_found("contact", contact_id)
    return c


@router.get("", response_model=Paginated[ContactSummary])
def list_contacts(pp: PageParams = Depends(page_params), q: str | None = None, company_id: int | None = None,
                  role_category: str | None = None, department: str | None = None, email_status: str | None = None,
                  outreach_status: str | None = None, outreach_priority: str | None = None,
                  min_relevance: int | None = Query(None, ge=0, le=10), top_only: bool | None = None,
                  has_email: bool | None = None, follow_up_due: bool | None = None, sort: str | None = None,
                  db: Session = Depends(get_db), settings: Settings = Depends(get_app_settings)) -> dict:
    stmt = (select(Contact).join(Company, Contact.company_id == Company.id)
            .options(selectinload(Contact.company)))
    if q and q.strip():
        stmt = stmt.where(or_(ilike(Contact.full_name, q), ilike(Contact.designation, q),
                              ilike(Contact.department, q), ilike(Company.name, q),
                              ilike(Contact.professional_email, q)))
    if company_id is not None:
        stmt = stmt.where(Contact.company_id == company_id)
    if (v := parse_multi(role_category, RoleCategory, "role_category")):
        stmt = stmt.where(Contact.role_category.in_(v))
    if department and department.strip():
        stmt = stmt.where(ilike(Contact.department, department))
    if (v := parse_multi(email_status, VerificationStatus, "email_status")):
        stmt = stmt.where(Contact.email_status.in_(v))
    if (v := parse_multi(outreach_status, OutreachStatus, "outreach_status")):
        stmt = stmt.where(Contact.outreach_status.in_(v))
    if (v := parse_multi(outreach_priority, OutreachPriority, "outreach_priority")):
        stmt = stmt.where(Contact.outreach_priority.in_(v))
    if min_relevance is not None:
        stmt = stmt.where(Contact.relevance_score >= min_relevance)
    if top_only is not None:
        stmt = stmt.where(Contact.recommended_rank.is_not(None) if top_only else Contact.recommended_rank.is_(None))
    if has_email is not None:
        cond = Contact.email_status != VerificationStatus.not_available
        stmt = stmt.where(cond if has_email else ~cond)
    if follow_up_due is not None:
        today = today_local(settings)
        cond = Contact.next_follow_up_on <= today
        stmt = stmt.where(cond if follow_up_due else or_(Contact.next_follow_up_on.is_(None),
                                                         Contact.next_follow_up_on > today))
    allowed = {"relevance_score": Contact.relevance_score, "full_name": func.lower(Contact.full_name),
               "company_name": func.lower(Company.name), "designation": func.lower(Contact.designation),
               "outreach_status": Contact.outreach_status, "next_follow_up_on": Contact.next_follow_up_on,
               "last_contacted_on": Contact.last_contacted_on, "created_at": Contact.created_at,
               "updated_at": Contact.updated_at}
    stmt = stmt.order_by(*order_by(sort, allowed, "-relevance_score", Contact.id))
    rows, total, pages = paginate(db, stmt, pp.page, pp.page_size)
    return page_envelope([contact_summary(r[0]) for r in rows], total, pp.page, pp.page_size, pages)


@router.get("/facets", response_model=ContactFacets)
def contact_facets(db: Session = Depends(get_db)) -> dict:
    def facet(col, where=None, limit=None):
        stmt = select(col, func.count(Contact.id)).group_by(col).order_by(func.count(Contact.id).desc(), col)
        if where is not None:
            stmt = stmt.where(where)
        if limit:
            stmt = stmt.limit(limit)
        return [{"value": getattr(v, "value", v), "count": n} for v, n in db.execute(stmt).all()]
    return {"role_categories": facet(Contact.role_category),
            "departments": facet(Contact.department, Contact.department.is_not(None), 50),
            "email_statuses": facet(Contact.email_status), "outreach_statuses": facet(Contact.outreach_status)}


@router.get("/{contact_id}", response_model=ContactDetail)
def get_contact(contact_id: int, db: Session = Depends(get_db)) -> dict:
    return contact_detail(db, _get(db, contact_id))


@router.patch("/{contact_id}", response_model=ContactDetail)
def patch_contact(contact_id: int, body: ContactUpdate, db: Session = Depends(get_db)) -> dict:
    c = _get(db, contact_id)
    updates = body.model_dump(exclude_unset=True)
    unlock = updates.pop("unlock_fields", None) or []
    changed: list[str] = []

    def put(fld, value, lock):
        if set_field(db, EntityType.contact, c, fld, value, ChangeSource.user, lock=lock):
            changed.append(fld)

    if "professional_email" in updates or "email_status" in updates:
        email = updates.pop("professional_email", c.professional_email)
        status = updates.pop("email_status", None)
        email = (email or "").strip() or None
        if email is not None and not EMAIL_RE.match(email):
            raise validation_error(["body", "professional_email"], "Enter a valid email address.")
        if "professional_email" in body.model_fields_set and email is not None and status is None:
            raise validation_error(["body", "email_status"], "email_status is required when setting an email.")
        if (email is None and status is not None and VerificationStatus(status) != VerificationStatus.not_available
                and "professional_email" not in body.model_fields_set):
            raise validation_error(["body", "professional_email"],
                                   "This contact has no email; set professional_email together with email_status.")
        if email is None:
            status = VerificationStatus.not_available
        elif status is None:
            status = c.email_status
        status = VerificationStatus(status)
        if email is not None and status == VerificationStatus.not_available:
            if "professional_email" in body.model_fields_set:
                raise validation_error(["body", "email_status"], "email_status cannot be not_available for an email.")
            email = None
        if status == VerificationStatus.estimated and (email != c.professional_email or
                                                       str(c.email_status) != VerificationStatus.estimated.value):
            raise validation_error(["body", "email_status"],
                                   "Estimated emails come only from research evidence; choose another status.")
        if email != c.professional_email or status.value != str(c.email_status):
            put("professional_email", email, True)
            put("email_status", status, True)
            if status != VerificationStatus.estimated:
                set_field(db, EntityType.contact, c, "email_pattern", None, ChangeSource.user)
                if email is None or "professional_email" in body.model_fields_set:
                    set_field(db, EntityType.contact, c, "email_source_url", None, ChangeSource.user)
    if "linkedin_url" in updates:
        raw = (updates.pop("linkedin_url") or "").strip()
        if raw:
            slug = linkedin_profile_slug(raw)
            if not slug:
                raise validation_error(["body", "linkedin_url"], "LinkedIn URL must look like linkedin.com/in/<name>.")
            other = db.scalars(select(Contact).where(Contact.linkedin_slug == slug, Contact.id != c.id)).first()
            if other is not None:
                raise ApiError(409, "conflict", f"Another contact ({other.full_name}) already has this LinkedIn URL.",
                               {"field": "linkedin_url", "existing_id": other.id})
            put("linkedin_url", canonical_linkedin_profile_url(slug), True)
            c.linkedin_slug = slug
        else:
            put("linkedin_url", None, True)
            c.linkedin_slug = None
    if "phone" in updates:
        phone = (updates.pop("phone") or "").strip() or None
        put("phone", phone and phone[:50], True)
        if phone is None:
            set_field(db, EntityType.contact, c, "phone_status", VerificationStatus.not_available, ChangeSource.user)
            set_field(db, EntityType.contact, c, "phone_source_url", None, ChangeSource.user)
        elif str(c.phone_status) == VerificationStatus.not_available.value:
            set_field(db, EntityType.contact, c, "phone_status", VerificationStatus.public_unverified,
                      ChangeSource.user)
    old_status = str(c.outreach_status)
    for fld, value in updates.items():
        if isinstance(value, str) and fld not in ("outreach_status",):
            value = value.strip() or None
        put(fld, value, fld in ("designation", "department", "location"))
    if unlock:
        unlock_fields(c, unlock)
    if str(c.outreach_status) != old_status:
        log_activity(db, ActivityKind.record_updated,
                     f"{c.full_name}: outreach status {OUTREACH_STATUS_LABELS.get(old_status, old_status)} → "
                     f"{OUTREACH_STATUS_LABELS.get(str(c.outreach_status), str(c.outreach_status))}",
                     entity_type=EntityType.contact, entity_id=c.id)
        recompute_top_contacts(db, c.company)
        recompute_company_priority(db, c.company)
    elif changed:
        log_activity(db, ActivityKind.record_updated, f"Edited contact {c.full_name}: {', '.join(changed)}",
                     entity_type=EntityType.contact, entity_id=c.id)
        if {"professional_email", "email_status"} & set(changed):
            recompute_top_contacts(db, c.company)
            recompute_company_priority(db, c.company)
    db.commit()
    db.refresh(c)
    return contact_detail(db, c)


@router.delete("/{contact_id}", status_code=204)
def delete_contact(contact_id: int, db: Session = Depends(get_db)) -> Response:
    c = _get(db, contact_id)
    company = c.company
    delete_entity(db, EntityType.contact, c)
    recompute_top_contacts(db, company)
    recompute_company_priority(db, company)
    db.commit()
    return Response(status_code=204)


@router.get("/{contact_id}/history", response_model=Paginated[FieldChangeOut])
def contact_history(contact_id: int, pp: PageParams = Depends(page_params), field: str | None = None,
                    db: Session = Depends(get_db)) -> dict:
    _get(db, contact_id)
    return history_page(db, EntityType.contact, contact_id, pp, field)
