"""Overview aggregates (API.md §5). Live queries, never cached."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.config import Settings
from app.db import utcnow
from app.models import Company, Contact, Opportunity, OutreachMessage, ResearchJob, ResearchQueueItem
from app.models.enums import (
    DOMAIN_GROUPS,
    JobStatus,
    MessageDirection,
    MessageStatus,
    OpportunityDomain,
    OpportunityStatus,
    OutreachStatus,
    QueueStatus,
    ResearchDepth,
    VerificationStatus,
)
from app.services.serializers import company_count_columns, company_summary, job_summary, opportunity_summary


def _count(session: Session, stmt) -> int:
    return int(session.scalar(stmt) or 0)


def overview(session: Session, settings: Settings, today: date) -> dict:
    c = func.count
    totals = {
        "companies": _count(session, select(c(Company.id))),
        "companies_full": _count(session, select(c(Company.id)).where(Company.research_depth == ResearchDepth.full)),
        "companies_light": _count(session, select(c(Company.id)).where(Company.research_depth == ResearchDepth.light)),
        "contacts": _count(session, select(c(Contact.id))),
        "verified_emails": _count(session, select(c(Contact.id)).where(
            Contact.email_status == VerificationStatus.verified)),
        "public_emails": _count(session, select(c(Contact.id)).where(
            Contact.email_status == VerificationStatus.public_unverified)),
        "estimated_emails": _count(session, select(c(Contact.id)).where(
            Contact.email_status == VerificationStatus.estimated)),
        "opportunities_shortlisted": _count(session, select(c(Opportunity.id)).where(Opportunity.shortlisted.is_(True))),
        "active_opportunities": _count(session, select(c(Opportunity.id)).where(
            Opportunity.shortlisted.is_(True), Opportunity.status == OpportunityStatus.currently_open,
            or_(Opportunity.deadline.is_(None), Opportunity.deadline >= today))),
    }
    rows = session.execute(select(Opportunity.domain, c(Opportunity.id)).where(
        Opportunity.shortlisted.is_(True), Opportunity.status != OpportunityStatus.closed)
        .group_by(Opportunity.domain)).all()
    by_domain = {getattr(d, "value", d): n for d, n in rows}
    domain_counts = {d.value: int(by_domain.get(d.value, 0)) for d in OpportunityDomain}
    domain_groups = {g.value: sum(domain_counts[d.value] for d in ds) for g, ds in DOMAIN_GROUPS.items()}

    pending_statuses = (OutreachStatus.planned, OutreachStatus.contacted)
    outreach = {
        "emails_sent": _count(session, select(c(OutreachMessage.id)).where(
            OutreachMessage.direction == MessageDirection.outbound, OutreachMessage.status == MessageStatus.sent)),
        "replies": _count(session, select(c(OutreachMessage.id)).where(
            OutreachMessage.direction == MessageDirection.inbound)),
        "follow_ups_pending": _count(session, select(c(Contact.id)).where(
            Contact.next_follow_up_on.is_not(None), Contact.outreach_status.in_(pending_statuses))),
        "follow_ups_overdue": _count(session, select(c(Contact.id)).where(
            Contact.next_follow_up_on.is_not(None), Contact.outreach_status.in_(pending_statuses),
            Contact.next_follow_up_on < today)),
    }
    week_ago = utcnow() - timedelta(days=7)
    cost = session.scalar(select(func.sum(ResearchJob.estimated_cost_usd)).where(ResearchJob.created_at >= week_ago))
    research = {
        "jobs_queued": _count(session, select(c(ResearchJob.id)).where(ResearchJob.status == JobStatus.queued)),
        "jobs_running": _count(session, select(c(ResearchJob.id)).where(ResearchJob.status == JobStatus.running)),
        "pending_queue_items": _count(session, select(c(ResearchQueueItem.id)).where(
            ResearchQueueItem.status == QueueStatus.pending)),
        "jobs_last_7_days": _count(session, select(c(ResearchJob.id)).where(ResearchJob.created_at >= week_ago)),
        "cost_last_7_days_usd": round(float(cost), 4) if cost is not None else None,
        "last_job_finished_at": session.scalar(select(func.max(ResearchJob.finished_at))),
    }
    if research["last_job_finished_at"] is not None and research["last_job_finished_at"].tzinfo is None:
        from datetime import UTC
        research["last_job_finished_at"] = research["last_job_finished_at"].replace(tzinfo=UTC)

    upcoming = session.scalars(select(Opportunity).options(selectinload(Opportunity.company)).where(
        Opportunity.shortlisted.is_(True),
        Opportunity.status.in_([OpportunityStatus.currently_open, OpportunityStatus.not_yet_open]),
        Opportunity.deadline.is_not(None), Opportunity.deadline >= today)
        .order_by(Opportunity.deadline.asc(), Opportunity.id.desc()).limit(5)).all()
    cols = company_count_columns()
    top_rows = session.execute(select(Company, *[v.label(k) for k, v in cols.items()])
                               .order_by(Company.priority_score.desc().nulls_last(), Company.id.desc()).limit(5)).all()
    recent = session.scalars(select(ResearchJob).order_by(ResearchJob.created_at.desc(), ResearchJob.id.desc())
                             .limit(5)).all()
    return {
        "anthropic_configured": settings.anthropic_configured,
        "totals": totals,
        "domain_groups": domain_groups,
        "domain_counts": domain_counts,
        "outreach": outreach,
        "research": research,
        "upcoming_deadlines": [opportunity_summary(o, today) for o in upcoming],
        "top_companies": [company_summary(r[0], dict(r._mapping)) for r in top_rows],
        "recent_jobs": [job_summary(j) for j in recent],
    }
