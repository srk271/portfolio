"""Provenance rows, job result rows and entity deletion."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import utcnow
from app.models import Company, Contact, FieldChange, Opportunity, RecordSource, ResearchJobResult
from app.models.enums import ActivityKind, EntityType, ResultAction, SourceType
from app.services.activity import log_activity
from app.services.normalize import normalize_url, truncate

_ACTION_RANK = {ResultAction.unchanged: 1, ResultAction.updated: 2, ResultAction.created: 3}


def upsert_source(session: Session, *, entity_type: EntityType, entity_id: int, field: str, url: str,
                  title: str | None = None, source_type: SourceType = SourceType.other, snippet: str | None = None,
                  page_age: str | None = None, retrieved_at: datetime | None = None,
                  job_id: int | None = None) -> RecordSource:
    norm = normalize_url(url) or url
    norm = norm[:1000]
    field = (field or "*")[:64]
    row = session.scalars(select(RecordSource).where(
        RecordSource.entity_type == entity_type, RecordSource.entity_id == entity_id,
        RecordSource.field == field, RecordSource.url == norm,
    )).first()
    if row is None:
        for pending in session.new:  # same key added earlier in this flush cycle
            if (isinstance(pending, RecordSource) and pending.entity_type == entity_type
                    and pending.entity_id == entity_id and pending.field == field and pending.url == norm):
                row = pending
                break
    snippet = truncate(snippet, 500) if snippet else None
    if row is None:
        row = RecordSource(entity_type=entity_type, entity_id=entity_id, field=field, url=norm,
                           title=truncate(title, 500), source_type=source_type, snippet=snippet,
                           page_age=truncate(page_age, 64), retrieved_at=retrieved_at or utcnow(), job_id=job_id)
        session.add(row)
    else:
        row.retrieved_at = retrieved_at or utcnow()
        if snippet:
            row.snippet = snippet
        if title and not row.title:
            row.title = truncate(title, 500)
        row.source_type = source_type
        if job_id is not None:
            row.job_id = job_id
    return row


def add_job_result(session: Session, job_id: int, entity_type: EntityType, entity_id: int, action: ResultAction,
                   label: str) -> None:
    row = session.scalars(select(ResearchJobResult).where(
        ResearchJobResult.job_id == job_id, ResearchJobResult.entity_type == entity_type,
        ResearchJobResult.entity_id == entity_id,
    )).first()
    if row is None:
        session.add(ResearchJobResult(job_id=job_id, entity_type=entity_type, entity_id=entity_id, action=action,
                                      entity_label=truncate(label, 500) or "", created_at=utcnow()))
        session.flush()
    else:
        if _ACTION_RANK[ResultAction(action)] > _ACTION_RANK[ResultAction(row.action)]:
            row.action = action
        row.entity_label = truncate(label, 500) or row.entity_label


def company_label(company: Company) -> str:
    return company.name


def contact_label(contact: Contact, company_name: str) -> str:
    return f"{contact.full_name} ({company_name})"


def opportunity_label(opp: Opportunity, company_name: str) -> str:
    return f"{opp.title} — {company_name}"


def _purge_provenance(session: Session, entity_type: EntityType, ids: list[int]) -> None:
    if not ids:
        return
    session.execute(delete(RecordSource).where(RecordSource.entity_type == entity_type,
                                               RecordSource.entity_id.in_(ids)))
    session.execute(delete(FieldChange).where(FieldChange.entity_type == entity_type,
                                              FieldChange.entity_id.in_(ids)))


def delete_entity(session: Session, entity_type: EntityType, entity) -> None:
    """Delete a company/contact/opportunity plus its provenance rows (and children's for companies)."""
    if entity_type == EntityType.company:
        contact_ids = list(session.scalars(select(Contact.id).where(Contact.company_id == entity.id)))
        opp_ids = list(session.scalars(select(Opportunity.id).where(Opportunity.company_id == entity.id)))
        label = f"Deleted company {entity.name} ({len(contact_ids)} contacts, {len(opp_ids)} opportunities)"
        _purge_provenance(session, EntityType.contact, contact_ids)
        _purge_provenance(session, EntityType.opportunity, opp_ids)
    elif entity_type == EntityType.contact:
        label = f"Deleted contact {entity.full_name}"
    else:
        label = f"Deleted opportunity {entity.title}"
    _purge_provenance(session, entity_type, [entity.id])
    entity_id = entity.id
    session.delete(entity)
    session.flush()
    log_activity(session, ActivityKind.record_deleted, label, entity_type=entity_type, entity_id=entity_id)
