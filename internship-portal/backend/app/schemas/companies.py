from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.models.enums import HiringStatus
from app.schemas.automation import QueueItem
from app.schemas.common import CompanyRef, FacetValue, ISODateTime, NewsItem, Out, SourceRef
from app.schemas.contacts import ContactSummary
from app.schemas.opportunities import OpportunitySummary
from app.schemas.research import ResearchJobSummary


class CompanySummary(Out):
    id: int
    display_id: str
    name: str
    website: str | None
    domain: str | None
    industry: str | None
    headquarters: str | None
    hiring_status: str
    india_presence: str
    research_depth: str
    priority_score: int | None
    priority_explanation: str | None
    contacts_count: int
    verified_emails_count: int
    opportunities_count: int
    open_opportunities_count: int
    discovered_from: CompanyRef | None
    has_pending_queue_item: bool
    last_researched_at: ISODateTime | None
    created_at: ISODateTime
    updated_at: ISODateTime


class SimilarCompany(Out):
    id: int
    display_id: str
    name: str
    website: str | None
    research_depth: str
    priority_score: int | None
    queue_item_id: int | None
    queue_status: str | None


class CompanyDetail(CompanySummary):
    linkedin_url: str | None
    company_size: str | None
    office_locations: list[str]
    description: str | None
    core_business: str | None
    relevant_departments: list[str]
    finance_divisions: list[str]
    internship_availability: str | None
    runs_internship_program: str
    careers_url: str | None
    recent_announcements: list[NewsItem]
    recruitment_updates: list[NewsItem]
    domain_fit_score: int | None
    domain_fit_explanation: str | None
    outreach_strategy: str | None
    research_notes: str | None
    notes: str | None
    locked_fields: list[str]
    first_researched_at: ISODateTime | None
    top_contacts: list[ContactSummary]
    contacts: list[ContactSummary]
    opportunities: list[OpportunitySummary]
    sources: list[SourceRef]
    similar_companies: list[SimilarCompany]
    pending_queue_item: QueueItem | None
    active_job: ResearchJobSummary | None
    recent_jobs: list[ResearchJobSummary]


class CompanyUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    website: str | None = None
    industry: str | None = None
    headquarters: str | None = None
    hiring_status: HiringStatus | None = None
    careers_url: str | None = None
    priority_score: int | None = None
    outreach_strategy: str | None = None
    research_notes: str | None = None
    notes: str | None = None
    unlock_fields: list[str] | None = None


class CompanyFacets(Out):
    industries: list[FacetValue]
    hiring_statuses: list[FacetValue]
    research_depths: list[FacetValue]
