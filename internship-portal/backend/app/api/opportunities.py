from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.companies import history_page
from app.api.deps import PageParams, get_app_settings, get_db, page_params, today_local
from app.config import Settings
from app.db import utcnow
from app.errors import not_found, validation_error
from app.models import Company, Opportunity
from app.models.enums import (
    DOMAIN_GROUPS,
    ActivityKind,
    ApplicationStatus,
    ChangeSource,
    DomainGroup,
    EntityType,
    InternshipSeason,
    OpportunityDomain,
    OpportunityStatus,
)
from app.schemas.common import FieldChangeOut, Paginated
from app.schemas.opportunities import OpportunityDetail, OpportunityFacets, OpportunitySummary, OpportunityUpdate
from app.services.activity import log_activity
from app.services.merge import set_field, unlock_fields
from app.services.queries import ilike, order_by, page_envelope, paginate, parse_multi
from app.services.records import delete_entity
from app.services.scoring import recompute_company_priority
from app.services.serializers import opportunity_detail, opportunity_summary

router = APIRouter(prefix="/opportunities", tags=["opportunities"])


def _get(db: Session, opp_id: int) -> Opportunity:
    o = db.get(Opportunity, opp_id)
    if o is None:
        raise not_found("opportunity", opp_id)
    return o


def _shortlisted_filter(value: str | None):
    v = (value or "true").strip().lower()
    if v == "all":
        return None
    if v in ("true", "1", "yes"):
        return Opportunity.shortlisted.is_(True)
    if v in ("false", "0", "no"):
        return Opportunity.shortlisted.is_(False)
    raise validation_error(["query", "shortlisted"], "shortlisted must be true, false or all.", "enum")


@router.get("", response_model=Paginated[OpportunitySummary])
def list_opportunities(pp: PageParams = Depends(page_params), q: str | None = None, company_id: int | None = None,
                       domain: str | None = None, domain_group: str | None = None, status: str | None = None,
                       season: str | None = None, shortlisted: str | None = "true",
                       application_status: str | None = None, min_relevance: int | None = Query(None, ge=0, le=10),
                       deadline_from: date | None = None, deadline_to: date | None = None,
                       has_deadline: bool | None = None, sort: str | None = None, db: Session = Depends(get_db),
                       settings: Settings = Depends(get_app_settings)) -> dict:
    stmt = (select(Opportunity).join(Company, Opportunity.company_id == Company.id)
            .options(selectinload(Opportunity.company)))
    sl = _shortlisted_filter(shortlisted)
    if sl is not None:
        stmt = stmt.where(sl)
    if q and q.strip():
        stmt = stmt.where(or_(ilike(Opportunity.title, q), ilike(Company.name, q), ilike(Opportunity.location, q),
                              ilike(Opportunity.description, q)))
    if company_id is not None:
        stmt = stmt.where(Opportunity.company_id == company_id)
    domains: set[str] = set()
    if (v := parse_multi(domain, OpportunityDomain, "domain")):
        domains |= set(v)
    if (v := parse_multi(domain_group, DomainGroup, "domain_group")):
        for g in v:
            domains |= {d.value for d in DOMAIN_GROUPS[DomainGroup(g)]}
    if domains:
        stmt = stmt.where(Opportunity.domain.in_(sorted(domains)))
    if (v := parse_multi(status, OpportunityStatus, "status")):
        stmt = stmt.where(Opportunity.status.in_(v))
    if (v := parse_multi(season, InternshipSeason, "season")):
        stmt = stmt.where(Opportunity.season.in_(v))
    if (v := parse_multi(application_status, ApplicationStatus, "application_status")):
        stmt = stmt.where(Opportunity.application_status.in_(v))
    if min_relevance is not None:
        stmt = stmt.where(Opportunity.relevance_score >= min_relevance)
    if deadline_from:
        stmt = stmt.where(Opportunity.deadline >= deadline_from)
    if deadline_to:
        stmt = stmt.where(Opportunity.deadline <= deadline_to)
    if has_deadline is not None:
        stmt = stmt.where(Opportunity.deadline.is_not(None) if has_deadline else Opportunity.deadline.is_(None))
    allowed = {"deadline": Opportunity.deadline, "relevance_score": Opportunity.relevance_score,
               "title": func.lower(Opportunity.title), "company_name": func.lower(Company.name),
               "status": Opportunity.status, "last_checked_at": Opportunity.last_checked_at,
               "created_at": Opportunity.created_at}
    stmt = stmt.order_by(*order_by(sort, allowed, "deadline", Opportunity.id))
    rows, total, pages = paginate(db, stmt, pp.page, pp.page_size)
    today = today_local(settings)
    now = utcnow()
    return page_envelope([opportunity_summary(r[0], today, now) for r in rows], total, pp.page, pp.page_size, pages)


@router.get("/facets", response_model=OpportunityFacets)
def opportunity_facets(shortlisted: str | None = "true", db: Session = Depends(get_db)) -> dict:
    sl = _shortlisted_filter(shortlisted)

    def facet(col):
        stmt = select(col, func.count(Opportunity.id)).group_by(col).order_by(func.count(Opportunity.id).desc(), col)
        if sl is not None:
            stmt = stmt.where(sl)
        return [{"value": getattr(v, "value", v), "count": n} for v, n in db.execute(stmt).all()]
    return {"domains": facet(Opportunity.domain), "statuses": facet(Opportunity.status),
            "seasons": facet(Opportunity.season)}


@router.get("/{opp_id}", response_model=OpportunityDetail)
def get_opportunity(opp_id: int, db: Session = Depends(get_db), settings: Settings = Depends(get_app_settings)) -> dict:
    return opportunity_detail(db, _get(db, opp_id), today_local(settings))


@router.patch("/{opp_id}", response_model=OpportunityDetail)
def patch_opportunity(opp_id: int, body: OpportunityUpdate, db: Session = Depends(get_db),
                      settings: Settings = Depends(get_app_settings)) -> dict:
    o = _get(db, opp_id)
    updates = body.model_dump(exclude_unset=True)
    unlock = updates.pop("unlock_fields", None) or []
    changed = []
    for fld, value in updates.items():
        if fld in ("status", "shortlisted", "application_status") and value is None:
            raise validation_error(["body", fld], f"{fld} cannot be null.")
        if fld == "notes" and isinstance(value, str):
            value = value.strip() or None
        lock = fld in ("status", "deadline", "shortlisted")
        if set_field(db, EntityType.opportunity, o, fld, value, ChangeSource.user, lock=lock):
            changed.append(fld)
        if fld == "status":
            o.last_checked_at = utcnow()
    if unlock:
        unlock_fields(o, unlock)
    if changed:
        log_activity(db, ActivityKind.record_updated, f"Edited opportunity {o.title}: {', '.join(changed)}",
                     entity_type=EntityType.opportunity, entity_id=o.id)
        if {"status", "shortlisted"} & set(changed):
            recompute_company_priority(db, o.company)
    db.commit()
    db.refresh(o)
    return opportunity_detail(db, o, today_local(settings))


@router.delete("/{opp_id}", status_code=204)
def delete_opportunity(opp_id: int, db: Session = Depends(get_db)) -> Response:
    o = _get(db, opp_id)
    company = o.company
    delete_entity(db, EntityType.opportunity, o)
    recompute_company_priority(db, company)
    db.commit()
    return Response(status_code=204)


@router.get("/{opp_id}/history", response_model=Paginated[FieldChangeOut])
def opportunity_history(opp_id: int, pp: PageParams = Depends(page_params), field: str | None = None,
                        db: Session = Depends(get_db)) -> dict:
    _get(db, opp_id)
    return history_page(db, EntityType.opportunity, opp_id, pp, field)
