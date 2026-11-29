from __future__ import annotations

from app.schemas.common import ISODateTime, Out
from app.schemas.companies import CompanySummary
from app.schemas.opportunities import OpportunitySummary
from app.schemas.research import ResearchJobSummary


class OverviewTotals(Out):
    companies: int
    companies_full: int
    companies_light: int
    contacts: int
    verified_emails: int
    public_emails: int
    estimated_emails: int
    opportunities_shortlisted: int
    active_opportunities: int


class OverviewOutreach(Out):
    emails_sent: int
    replies: int
    follow_ups_pending: int
    follow_ups_overdue: int


class OverviewResearch(Out):
    jobs_queued: int
    jobs_running: int
    pending_queue_items: int
    jobs_last_7_days: int
    cost_last_7_days_usd: float | None
    last_job_finished_at: ISODateTime | None


class OverviewResponse(Out):
    anthropic_configured: bool
    totals: OverviewTotals
    domain_groups: dict[str, int]
    domain_counts: dict[str, int]
    outreach: OverviewOutreach
    research: OverviewResearch
    upcoming_deadlines: list[OpportunitySummary]
    top_companies: list[CompanySummary]
    recent_jobs: list[ResearchJobSummary]
