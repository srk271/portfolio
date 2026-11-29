from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict

from app.models.enums import OutreachStatus, VerificationStatus
from app.schemas.common import CompanyRef, FacetValue, ISODateTime, OtherContact, Out, SourceRef
from app.schemas.outreach import OutreachThreadSummary


class ContactSummary(Out):
    id: int
    display_id: str
    full_name: str
    company: CompanyRef
    designation: str | None
    department: str | None
    role_category: str
    seniority: str
    location: str | None
    linkedin_url: str | None
    professional_email: str | None
    email_status: str
    phone: str | None
    phone_status: str
    relevance_score: int | None
    relevance_explanation: str | None
    recommended_rank: int | None
    outreach_priority: str
    outreach_status: str
    last_contacted_on: date | None
    next_follow_up_on: date | None
    is_submitted_input: bool
    source_url: str
    last_verified_at: ISODateTime
    created_at: ISODateTime
    updated_at: ISODateTime


class ContactDetail(ContactSummary):
    background: str | None
    previous_experience: list[str]
    education: list[str]
    other_contacts: list[OtherContact]
    why_relevant: str | None
    recruitment_relevance: str | None
    outreach_approach: str | None
    email_source_url: str | None
    email_pattern: str | None
    phone_source_url: str | None
    role_current_confidence: str
    notes: str | None
    locked_fields: list[str]
    sources: list[SourceRef]
    outreach_threads: list[OutreachThreadSummary]
    company_outreach_strategy: str | None


class ContactUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    designation: str | None = None
    department: str | None = None
    location: str | None = None
    linkedin_url: str | None = None
    professional_email: str | None = None
    email_status: VerificationStatus | None = None
    phone: str | None = None
    outreach_status: OutreachStatus | None = None
    last_contacted_on: date | None = None
    next_follow_up_on: date | None = None
    notes: str | None = None
    unlock_fields: list[str] | None = None


class ContactFacets(Out):
    role_categories: list[FacetValue]
    departments: list[FacetValue]
    email_statuses: list[FacetValue]
    outreach_statuses: list[FacetValue]
