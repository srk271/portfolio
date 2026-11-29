from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import PageParams, get_app_settings, get_db, notify_worker, page_params, today_local
from app.config import Settings
from app.errors import ApiError, not_found, validation_error
from app.models import Company, FieldChange
from app.models.enums import ActivityKind, ChangeSource, EntityType, HiringStatus, IndiaPresence, ResearchDepth
from app.schemas.common import FieldChangeOut, Paginated
from app.schemas.companies import CompanyDetail, CompanyFacets, CompanySummary, CompanyUpdate
from app.schemas.research import ResearchJobSummary
from app.services import jobs as job_service
from app.services.activity import log_activity
from app.services.merge import set_field, unlock_fields
from app.services.normalize import normalize_company_name, registrable_domain
from app.services.queries import ilike, order_by, page_envelope, paginate, parse_multi, parse_strings
from app.services.records import delete_entity
from app.services.scoring import recompute_company_priority
from app.services.serializers import company_count_columns, company_detail, company_summary, field_change, job_summary

router = APIRouter(prefix="/companies", tags=["companies"])

LOCKABLE = {"name", "website", "industry", "headquarters", "hiring_status", "careers_url", "priority_score",
            "outreach_strategy", "research_notes"}


def _get(db: Session, company_id: int) -> Company:
    c = db.get(Company, company_id)
    if c is None:
        raise not_found("company", company_id)
    return c


@router.get("", response_model=Paginated[CompanySummary])
def list_companies(pp: PageParams = Depends(page_params), q: str | None = None, industry: str | None = None,
                   hiring_status: str | None = None, research_depth: str | None = None,
                   india_presence: str | None = None, min_priority: int | None = Query(None, ge=0, le=10),
                   has_open_opportunities: bool | None = None, discovered_from_company_id: int | None = None,
                   sort: str | None = None, db: Session = Depends(get_db)) -> dict:
    cols = company_count_columns()
    stmt = select(Company, *[v.label(k) for k, v in cols.items()]).options(selectinload(Company.discovered_from))
    if q and q.strip():
        stmt = stmt.where(or_(ilike(Company.name, q), ilike(Company.domain, q), ilike(Company.industry, q),
                              ilike(Company.headquarters, q)))
    if (v := parse_strings(industry)):
        stmt = stmt.where(Company.industry.in_(v))
    if (v := parse_multi(hiring_status, HiringStatus, "hiring_status")):
        stmt = stmt.where(Company.hiring_status.in_(v))
    if (v := parse_multi(research_depth, ResearchDepth, "research_depth")):
        stmt = stmt.where(Company.research_depth.in_(v))
    if (v := parse_multi(india_presence, IndiaPresence, "india_presence")):
        stmt = stmt.where(Company.india_presence.in_(v))
    if min_priority is not None:
        stmt = stmt.where(Company.priority_score >= min_priority)
    if has_open_opportunities is not None:
        stmt = stmt.where((cols["open_opportunities_count"] > 0) if has_open_opportunities
                          else (cols["open_opportunities_count"] == 0))
    if discovered_from_company_id is not None:
        stmt = stmt.where(Company.discovered_from_company_id == discovered_from_company_id)
    allowed = {"priority_score": Company.priority_score, "name": func.lower(Company.name),
               "last_researched_at": Company.last_researched_at, "created_at": Company.created_at,
               "updated_at": Company.updated_at, "contacts_count": cols["contacts_count"],
               "open_opportunities_count": cols["open_opportunities_count"]}
    stmt = stmt.order_by(*order_by(sort, allowed, "-priority_score", Company.id))
    rows, total, pages = paginate(db, stmt, pp.page, pp.page_size)
    return page_envelope([company_summary(r[0], dict(r._mapping)) for r in rows], total, pp.page, pp.page_size, pages)


@router.get("/facets", response_model=CompanyFacets)
def company_facets(db: Session = Depends(get_db)) -> dict:
    def facet(col, where=None):
        stmt = select(col, func.count(Company.id)).group_by(col).order_by(func.count(Company.id).desc(), col)
        if where is not None:
            stmt = stmt.where(where)
        return [{"value": getattr(v, "value", v), "count": n} for v, n in db.execute(stmt).all()]
    return {"industries": facet(Company.industry, Company.industry.is_not(None)),
            "hiring_statuses": facet(Company.hiring_status), "research_depths": facet(Company.research_depth)}


@router.get("/{company_id}", response_model=CompanyDetail)
def get_company(company_id: int, db: Session = Depends(get_db), settings: Settings = Depends(get_app_settings)) -> dict:
    return company_detail(db, _get(db, company_id), today_local(settings))


@router.patch("/{company_id}", response_model=CompanyDetail)
def patch_company(company_id: int, body: CompanyUpdate, db: Session = Depends(get_db),
                  settings: Settings = Depends(get_app_settings)) -> dict:
    c = _get(db, company_id)
    updates = body.model_dump(exclude_unset=True)
    unlock = updates.pop("unlock_fields", None) or []
    changed: list[str] = []
    for fld, value in updates.items():
        if fld == "name":
            value = (value or "").strip()
            if not value:
                raise validation_error(["body", "name"], "Company name cannot be empty.")
            if set_field(db, EntityType.company, c, "name", value[:255], ChangeSource.user, lock=True):
                c.normalized_name = normalize_company_name(value)[:255]
                changed.append(fld)
            continue
        if fld == "website":
            website = (value or "").strip() or None
            domain = None
            if website:
                if not website.lower().startswith(("http://", "https://")):
                    website = "https://" + website
                domain = registrable_domain(website)
                if domain:
                    owner = db.scalars(select(Company).where(Company.domain == domain, Company.id != c.id)).first()
                    if owner is not None:
                        raise ApiError(409, "conflict", f"Another company ({owner.name}) already uses {domain}.",
                                       {"field": "website", "existing_id": owner.id})
            if set_field(db, EntityType.company, c, "website", website and website[:500], ChangeSource.user, lock=True):
                changed.append(fld)
            # domain is derived from website: lock it together so research never re-points it.
            set_field(db, EntityType.company, c, "domain", domain, ChangeSource.user, lock=True)
            continue
        if fld == "priority_score":
            if value is None:
                unlock_fields(c, ["priority_score"])
                recompute_company_priority(db, c)
                changed.append(fld)
                continue
            if not 0 <= value <= 10:
                raise validation_error(["body", "priority_score"], "priority_score must be between 0 and 10.")
        if isinstance(value, str):
            value = value.strip() or None
        if set_field(db, EntityType.company, c, fld, value, ChangeSource.user, lock=fld in LOCKABLE):
            changed.append(fld)
    if unlock:
        unlock_fields(c, [*unlock, "domain"] if "website" in unlock else unlock)
    if changed:
        log_activity(db, ActivityKind.record_updated, f"Edited company {c.name}: {', '.join(changed)}",
                     entity_type=EntityType.company, entity_id=c.id)
    db.commit()
    db.refresh(c)
    return company_detail(db, c, today_local(settings))


@router.delete("/{company_id}", status_code=204)
def delete_company(company_id: int, db: Session = Depends(get_db)) -> Response:
    delete_entity(db, EntityType.company, _get(db, company_id))
    db.commit()
    return Response(status_code=204)


@router.get("/{company_id}/history", response_model=Paginated[FieldChangeOut])
def company_history(company_id: int, pp: PageParams = Depends(page_params), field: str | None = None,
                    db: Session = Depends(get_db)) -> dict:
    _get(db, company_id)
    return history_page(db, EntityType.company, company_id, pp, field)


def history_page(db: Session, entity_type: EntityType, entity_id: int, pp: PageParams, field: str | None) -> dict:
    stmt = select(FieldChange).where(FieldChange.entity_type == entity_type, FieldChange.entity_id == entity_id)
    if field:
        stmt = stmt.where(FieldChange.field == field)
    stmt = stmt.order_by(FieldChange.changed_at.desc(), FieldChange.id.desc())
    rows, total, pages = paginate(db, stmt, pp.page, pp.page_size)
    return page_envelope([field_change(r[0]) for r in rows], total, pp.page, pp.page_size, pages)


@router.post("/{company_id}/research", status_code=202, response_model=ResearchJobSummary)
def research_company(company_id: int, request: Request, db: Session = Depends(get_db),
                     settings: Settings = Depends(get_app_settings)) -> dict:
    job = job_service.rerun_company(db, settings, _get(db, company_id))
    notify_worker(request)
    db.refresh(job)
    return job_summary(job)
