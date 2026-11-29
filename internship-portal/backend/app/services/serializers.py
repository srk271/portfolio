"""ORM -> API dicts (validated by the response models). Computes display IDs, counts, staleness."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.orm import Session

from app.db import utcnow
from app.models import (
    Company,
    Contact,
    FieldChange,
    Opportunity,
    OutreachMessage,
    OutreachThread,
    RecordSource,
    ResearchJob,
    ResearchJobEvent,
    ResearchJobResult,
    ResearchQueueItem,
)
from app.models.enums import (
    ACTIVE_JOB_STATUSES,
    EntityType,
    JobStatus,
    OpportunityStatus,
    QueueStatus,
    VerificationStatus,
)
from app.models.labels import DOMAIN_LABELS, OPPORTUNITY_STATUS_LABELS

ACTIVE_QUEUE = (QueueStatus.pending, QueueStatus.queued)


def _v(x):
    return getattr(x, "value", x)


def display_id(prefix: str, id_: int) -> str:
    return f"{prefix}-{id_:06d}"


def company_ref(c: Company | None) -> dict | None:
    if c is None:
        return None
    return {"id": c.id, "display_id": display_id("CMP", c.id), "name": c.name}


def contact_ref(ct: Contact) -> dict:
    return {"id": ct.id, "display_id": display_id("CON", ct.id), "full_name": ct.full_name,
            "designation": ct.designation, "company": company_ref(ct.company)}


def source_ref(rs: RecordSource) -> dict:
    return {"id": rs.id, "url": rs.url, "title": rs.title, "source_type": _v(rs.source_type), "field": rs.field,
            "snippet": rs.snippet, "page_age": rs.page_age, "retrieved_at": rs.retrieved_at, "job_id": rs.job_id}


def field_change(fc: FieldChange) -> dict:
    return {"id": fc.id, "entity_type": _v(fc.entity_type), "entity_id": fc.entity_id, "field": fc.field,
            "old_value": fc.old_value, "new_value": fc.new_value, "change_source": _v(fc.change_source),
            "job_id": fc.job_id, "changed_at": fc.changed_at}


def sources_for(session: Session, entity_type: EntityType, entity_id: int) -> list[dict]:
    rows = session.scalars(select(RecordSource).where(RecordSource.entity_type == entity_type,
                                                      RecordSource.entity_id == entity_id)
                           .order_by(RecordSource.field, RecordSource.id)).all()
    return [source_ref(r) for r in rows]


# --- companies -------------------------------------------------------------------------------------------

def company_count_columns() -> dict[str, Any]:
    contacts = (select(func.count(Contact.id)).where(Contact.company_id == Company.id)
                .correlate(Company).scalar_subquery())
    verified = (select(func.count(Contact.id))
                .where(Contact.company_id == Company.id, Contact.email_status == VerificationStatus.verified)
                .correlate(Company).scalar_subquery())
    opps = (select(func.count(Opportunity.id))
            .where(Opportunity.company_id == Company.id, Opportunity.shortlisted.is_(True))
            .correlate(Company).scalar_subquery())
    open_opps = (select(func.count(Opportunity.id))
                 .where(Opportunity.company_id == Company.id, Opportunity.shortlisted.is_(True),
                        Opportunity.status == OpportunityStatus.currently_open)
                 .correlate(Company).scalar_subquery())
    pending = exists().where(ResearchQueueItem.company_id == Company.id,
                             ResearchQueueItem.status.in_(ACTIVE_QUEUE)).correlate(Company)
    return {"contacts_count": contacts, "verified_emails_count": verified, "opportunities_count": opps,
            "open_opportunities_count": open_opps, "has_pending_queue_item": pending}


def company_counts(session: Session, company_id: int) -> dict:
    cols = company_count_columns()
    row = session.execute(select(*[c.label(k) for k, c in cols.items()])
                          .select_from(Company).where(Company.id == company_id)).one()
    return dict(row._mapping)


def company_summary(c: Company, counts: dict) -> dict:
    return {
        "id": c.id, "display_id": display_id("CMP", c.id), "name": c.name, "website": c.website,
        "domain": c.domain, "industry": c.industry, "headquarters": c.headquarters,
        "hiring_status": _v(c.hiring_status), "india_presence": _v(c.india_presence),
        "research_depth": _v(c.research_depth), "priority_score": c.priority_score,
        "priority_explanation": c.priority_explanation,
        "contacts_count": int(counts.get("contacts_count") or 0),
        "verified_emails_count": int(counts.get("verified_emails_count") or 0),
        "opportunities_count": int(counts.get("opportunities_count") or 0),
        "open_opportunities_count": int(counts.get("open_opportunities_count") or 0),
        "discovered_from": company_ref(c.discovered_from),
        "has_pending_queue_item": bool(counts.get("has_pending_queue_item")),
        "last_researched_at": c.last_researched_at, "created_at": c.created_at, "updated_at": c.updated_at,
    }


def _news(items: list) -> list[dict]:
    out = []
    for it in items or []:
        if not isinstance(it, dict) or not it.get("url"):
            continue
        d = None
        if it.get("date"):
            try:
                d = date.fromisoformat(it["date"])
            except ValueError:
                d = None
        out.append({"title": it.get("title") or "", "date": d, "url": it["url"]})
    return out


def company_detail(session: Session, c: Company, today: date) -> dict:
    data = company_summary(c, company_counts(session, c.id))
    contacts = session.scalars(select(Contact).where(Contact.company_id == c.id)
                               .order_by(Contact.relevance_score.desc().nulls_last(), Contact.id)).all()
    opps = session.scalars(select(Opportunity).where(Opportunity.company_id == c.id)
                           .order_by(Opportunity.shortlisted.desc(), Opportunity.relevance_score.desc().nulls_last(),
                                     Opportunity.id)).all()
    similar = session.scalars(select(Company).where(Company.discovered_from_company_id == c.id)
                              .order_by(Company.id)).all()
    sim_out = []
    for sc in similar:
        item = session.scalars(select(ResearchQueueItem).where(ResearchQueueItem.company_id == sc.id)
                               .order_by(ResearchQueueItem.id.desc())).first()
        sim_out.append({"id": sc.id, "display_id": display_id("CMP", sc.id), "name": sc.name, "website": sc.website,
                        "research_depth": _v(sc.research_depth), "priority_score": sc.priority_score,
                        "queue_item_id": item.id if item else None, "queue_status": _v(item.status) if item else None})
    pending = session.scalars(select(ResearchQueueItem).where(ResearchQueueItem.company_id == c.id,
                                                              ResearchQueueItem.status.in_(ACTIVE_QUEUE))
                              .order_by(ResearchQueueItem.id.desc())).first()
    active = session.scalars(select(ResearchJob).where(ResearchJob.target_company_id == c.id,
                                                       ResearchJob.status.in_(ACTIVE_JOB_STATUSES))
                             .order_by(ResearchJob.id.desc())).first()
    touched = select(ResearchJobResult.job_id).where(ResearchJobResult.entity_type == EntityType.company,
                                                     ResearchJobResult.entity_id == c.id)
    recent = session.scalars(select(ResearchJob).where(or_(ResearchJob.id.in_(touched),
                                                           ResearchJob.target_company_id == c.id))
                             .order_by(ResearchJob.created_at.desc(), ResearchJob.id.desc()).limit(10)).all()
    data.update({
        "linkedin_url": c.linkedin_url, "company_size": c.company_size, "office_locations": c.office_locations or [],
        "description": c.description, "core_business": c.core_business,
        "relevant_departments": c.relevant_departments or [], "finance_divisions": c.finance_divisions or [],
        "internship_availability": c.internship_availability,
        "runs_internship_program": _v(c.runs_internship_program), "careers_url": c.careers_url,
        "recent_announcements": _news(c.recent_announcements), "recruitment_updates": _news(c.recruitment_updates),
        "domain_fit_score": c.domain_fit_score, "domain_fit_explanation": c.domain_fit_explanation,
        "outreach_strategy": c.outreach_strategy, "research_notes": c.research_notes, "notes": c.notes,
        "locked_fields": c.locked_fields or [], "first_researched_at": c.first_researched_at,
        "top_contacts": [contact_summary(x) for x in sorted((x for x in contacts if x.recommended_rank),
                                                            key=lambda x: x.recommended_rank)],
        "contacts": [contact_summary(x) for x in contacts],
        "opportunities": [opportunity_summary(o, today) for o in opps],
        "sources": sources_for(session, EntityType.company, c.id),
        "similar_companies": sim_out,
        "pending_queue_item": queue_item(pending) if pending else None,
        "active_job": job_summary(active) if active else None,
        "recent_jobs": [job_summary(j) for j in recent],
    })
    return data


# --- contacts -----------------------------------------------------------------------------------------------

def contact_summary(ct: Contact) -> dict:
    return {
        "id": ct.id, "display_id": display_id("CON", ct.id), "full_name": ct.full_name,
        "company": company_ref(ct.company), "designation": ct.designation, "department": ct.department,
        "role_category": _v(ct.role_category), "seniority": _v(ct.seniority), "location": ct.location,
        "linkedin_url": ct.linkedin_url, "professional_email": ct.professional_email,
        "email_status": _v(ct.email_status), "phone": ct.phone, "phone_status": _v(ct.phone_status),
        "relevance_score": ct.relevance_score, "relevance_explanation": ct.relevance_explanation,
        "recommended_rank": ct.recommended_rank, "outreach_priority": _v(ct.outreach_priority),
        "outreach_status": _v(ct.outreach_status), "last_contacted_on": ct.last_contacted_on,
        "next_follow_up_on": ct.next_follow_up_on, "is_submitted_input": bool(ct.is_submitted_input),
        "source_url": ct.source_url, "last_verified_at": ct.last_verified_at, "created_at": ct.created_at,
        "updated_at": ct.updated_at,
    }


def contact_detail(session: Session, ct: Contact) -> dict:
    data = contact_summary(ct)
    threads = session.scalars(select(OutreachThread).where(OutreachThread.contact_id == ct.id)
                              .order_by(OutreachThread.updated_at.desc())).all()
    others = []
    for o in ct.other_contacts or []:
        if isinstance(o, dict) and o.get("value"):
            others.append({"label": o.get("label") or "Link", "value": o["value"], "url": o.get("url")})
    data.update({
        "background": ct.background, "previous_experience": ct.previous_experience or [],
        "education": ct.education or [], "other_contacts": others, "why_relevant": ct.why_relevant,
        "recruitment_relevance": ct.recruitment_relevance, "outreach_approach": ct.outreach_approach,
        "email_source_url": ct.email_source_url, "email_pattern": ct.email_pattern,
        "phone_source_url": ct.phone_source_url, "role_current_confidence": _v(ct.role_current_confidence),
        "notes": ct.notes, "locked_fields": ct.locked_fields or [],
        "sources": sources_for(session, EntityType.contact, ct.id),
        "outreach_threads": [thread_summary(t) for t in threads],
        "company_outreach_strategy": ct.company.outreach_strategy if ct.company else None,
    })
    return data


# --- opportunities ------------------------------------------------------------------------------------------

def opportunity_summary(o: Opportunity, today: date, now: datetime | None = None) -> dict:
    now = now or utcnow()
    stale = _v(o.status) == OpportunityStatus.currently_open.value and o.last_checked_at < now - timedelta(days=30)
    return {
        "id": o.id, "display_id": display_id("OPP", o.id), "company": company_ref(o.company), "title": o.title,
        "domain": _v(o.domain), "status": _v(o.status), "season": _v(o.season), "location": o.location,
        "duration": o.duration, "stipend": o.stipend, "deadline": o.deadline, "deadline_text": o.deadline_text,
        "application_url": o.application_url, "relevance_score": o.relevance_score,
        "relevance_explanation": o.relevance_explanation, "shortlisted": bool(o.shortlisted),
        "application_status": _v(o.application_status), "is_stale": bool(stale),
        "days_until_deadline": (o.deadline - today).days if o.deadline else None,
        "source_url": o.source_url, "last_checked_at": o.last_checked_at, "created_at": o.created_at,
        "updated_at": o.updated_at,
    }


def opportunity_detail(session: Session, o: Opportunity, today: date) -> dict:
    data = opportunity_summary(o, today)
    data.update({
        "description": o.description, "qualifications": o.qualifications, "required_skills": o.required_skills or [],
        "preferred_education": o.preferred_education, "role_family": _v(o.role_family),
        "accessibility": _v(o.accessibility), "status_evidence": o.status_evidence, "notes": o.notes,
        "locked_fields": o.locked_fields or [], "sources": sources_for(session, EntityType.opportunity, o.id),
    })
    return data


# --- research jobs ---------------------------------------------------------------------------------------------

def job_summary(j: ResearchJob) -> dict:
    return {
        "id": j.id, "display_id": display_id("JOB", j.id), "batch_id": j.batch_id, "input_text": j.input_text,
        "input_type": _v(j.input_type), "classification_method": _v(j.classification_method), "mode": _v(j.mode),
        "origin": _v(j.origin), "status": _v(j.status), "current_step": _v(j.current_step),
        "progress_percent": j.progress_percent, "current_message": j.current_message,
        "target_company": company_ref(j.target_company), "summary": j.summary,
        "counts": {"companies": j.companies_found, "contacts": j.contacts_found,
                   "opportunities": j.opportunities_found},
        "warnings_count": len(j.warnings or []), "error_code": j.error_code, "error_message": j.error_message,
        "estimated_cost_usd": float(j.estimated_cost_usd) if j.estimated_cost_usd is not None else None,
        "created_at": j.created_at, "started_at": j.started_at, "finished_at": j.finished_at,
    }


def classification_out(c: dict | None) -> dict:
    c = c or {}
    keys = ("company_name", "person_name", "role_title", "location_hint", "url", "linkedin_slug", "linkedin_job_id",
            "name_guess", "confidence", "explanation")
    return {k: (c.get(k) or None) for k in keys}


def event_out(e: ResearchJobEvent) -> dict:
    return {"id": e.id, "level": _v(e.level), "step": _v(e.step), "message": e.message,
            "progress_percent": e.progress_percent, "created_at": e.created_at}


def _result_entities(session: Session, results: list[ResearchJobResult]) -> dict[str, list[dict]]:
    by_type: dict[str, list[ResearchJobResult]] = {"company": [], "contact": [], "opportunity": []}
    for r in results:
        by_type[_v(r.entity_type)].append(r)
    models = {"company": Company, "contact": Contact, "opportunity": Opportunity}
    out: dict[str, list[dict]] = {}
    for etype, rows in by_type.items():
        ids = [r.entity_id for r in rows]
        found = {e.id: e for e in session.scalars(select(models[etype]).where(models[etype].id.in_(ids)))} if ids else {}
        items = []
        for r in rows:
            e = found.get(r.entity_id)
            score = subtitle = None
            if e is not None:
                if etype == "company":
                    score, subtitle = e.priority_score, e.industry
                elif etype == "contact":
                    score, subtitle = e.relevance_score, e.designation
                else:
                    score = e.relevance_score
                    subtitle = f"{DOMAIN_LABELS.get(_v(e.domain), '')} · {OPPORTUNITY_STATUS_LABELS.get(_v(e.status), '')}"
            items.append({"entity_type": etype, "entity_id": r.entity_id, "action": _v(r.action),
                          "label": r.entity_label, "exists": e is not None, "score": score, "subtitle": subtitle})
        out[etype] = items
    return {"companies": out["company"], "contacts": out["contact"], "opportunities": out["opportunity"]}


def job_detail(session: Session, j: ResearchJob) -> dict:
    data = job_summary(j)
    events = session.scalars(select(ResearchJobEvent).where(ResearchJobEvent.job_id == j.id)
                             .order_by(ResearchJobEvent.id).limit(300)).all()
    results = session.scalars(select(ResearchJobResult).where(ResearchJobResult.job_id == j.id)
                              .order_by(ResearchJobResult.id)).all()
    ledger = []
    for e in j.ledger or []:
        if isinstance(e, dict) and e.get("id") and e.get("url"):
            ledger.append({"id": e["id"], "url": e["url"], "title": e.get("title"), "kinds": e.get("kinds") or [],
                           "source_type": e.get("source_type") or "other", "page_age": e.get("page_age"),
                           "retrieved_at": e.get("retrieved_at") or "", "snippets": e.get("snippets") or []})
    data.update({
        "classification": classification_out(j.classification), "pending_tasks": j.pending_tasks or [],
        "warnings": j.warnings or [], "attempts": j.attempts, "cancel_requested": bool(j.cancel_requested),
        "events": [event_out(e) for e in events], "results": _result_entities(session, list(results)),
        "usage": {"model": j.model, "input_tokens": int(j.input_tokens or 0), "output_tokens": int(j.output_tokens or 0),
                  "cache_creation_input_tokens": int(j.cache_creation_input_tokens or 0),
                  "cache_read_input_tokens": int(j.cache_read_input_tokens or 0),
                  "web_search_requests": int(j.web_search_requests or 0),
                  "web_fetch_requests": int(j.web_fetch_requests or 0),
                  "estimated_cost_usd": float(j.estimated_cost_usd) if j.estimated_cost_usd is not None else None},
        "report_company": j.report_company, "report_people": j.report_people, "ledger": ledger,
    })
    return data


# --- automation / outreach ---------------------------------------------------------------------------------------

def queue_item(q: ResearchQueueItem) -> dict:
    return {"id": q.id, "company": company_ref(q.company), "company_website": q.company.website if q.company else None,
            "input_text": q.input_text, "reason": q.reason, "suggested_by_job_id": q.suggested_by_job_id,
            "status": _v(q.status), "job_id": q.job_id, "job_status": _v(q.job.status) if q.job else None,
            "created_at": q.created_at, "updated_at": q.updated_at}


def activity_out(a) -> dict:
    return {"id": a.id, "kind": _v(a.kind), "message": a.message, "entity_type": _v(a.entity_type),
            "entity_id": a.entity_id, "job_id": a.job_id, "created_at": a.created_at}


def thread_summary(t: OutreachThread) -> dict:
    return {"id": t.id, "contact": contact_ref(t.contact), "email_address": t.email_address, "subject": t.subject,
            "initial_sent_on": t.initial_sent_on, "email_status": _v(t.email_status),
            "follow_up_count": t.follow_up_count, "first_follow_up_on": t.first_follow_up_on,
            "second_follow_up_on": t.second_follow_up_on, "last_reply_on": t.last_reply_on,
            "next_action": t.next_action, "next_action_due_on": t.next_action_due_on,
            "relationship_status": _v(t.relationship_status), "created_at": t.created_at, "updated_at": t.updated_at}


def message_out(m: OutreachMessage) -> dict:
    return {"id": m.id, "thread_id": m.thread_id, "direction": _v(m.direction), "kind": _v(m.kind),
            "status": _v(m.status), "subject": m.subject, "body": m.body, "occurred_at": m.occurred_at,
            "created_at": m.created_at}


def thread_detail(session: Session, t: OutreachThread) -> dict:
    data = thread_summary(t)
    msgs = session.scalars(select(OutreachMessage).where(OutreachMessage.thread_id == t.id)
                           .order_by(OutreachMessage.occurred_at, OutreachMessage.id)).all()
    data["messages"] = [message_out(m) for m in msgs]
    return data


_ = (and_, JobStatus)
