from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict

from app.models.enums import ApplicationStatus, OpportunityStatus
from app.schemas.common import CompanyRef, FacetValue, ISODateTime, Out, SourceRef


class OpportunitySummary(Out):
    id: int
    display_id: str
    company: CompanyRef
    title: str
    domain: str
    status: str
    season: str
    location: str | None
    duration: str | None
    stipend: str | None
    deadline: date | None
    deadline_text: str | None
    application_url: str | None
    relevance_score: int | None
    relevance_explanation: str | None
    shortlisted: bool
    application_status: str
    is_stale: bool
    days_until_deadline: int | None
    source_url: str
    last_checked_at: ISODateTime
    created_at: ISODateTime
    updated_at: ISODateTime


class OpportunityDetail(OpportunitySummary):
    description: str | None
    qualifications: str | None
    required_skills: list[str]
    preferred_education: str | None
    role_family: str
    accessibility: str
    status_evidence: str | None
    notes: str | None
    locked_fields: list[str]
    sources: list[SourceRef]


class OpportunityUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: OpportunityStatus | None = None
    deadline: date | None = None
    shortlisted: bool | None = None
    application_status: ApplicationStatus | None = None
    notes: str | None = None
    unlock_fields: list[str] | None = None


class OpportunityFacets(Out):
    domains: list[FacetValue]
    statuses: list[FacetValue]
    seasons: list[FacetValue]
