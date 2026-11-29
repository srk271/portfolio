from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CompanyRef, ISODateTime, Out


class Classification(Out):
    company_name: str | None = None
    person_name: str | None = None
    role_title: str | None = None
    location_hint: str | None = None
    url: str | None = None
    linkedin_slug: str | None = None
    linkedin_job_id: str | None = None
    name_guess: str | None = None
    confidence: str | None = None
    explanation: str | None = None


class JobCounts(Out):
    companies: int
    contacts: int
    opportunities: int


class ResearchJobSummary(Out):
    id: int
    display_id: str
    batch_id: str
    input_text: str
    input_type: str
    classification_method: str
    mode: str
    origin: str
    status: str
    current_step: str
    progress_percent: int
    current_message: str | None
    target_company: CompanyRef | None
    summary: str | None
    counts: JobCounts
    warnings_count: int
    error_code: str | None
    error_message: str | None
    estimated_cost_usd: float | None
    created_at: ISODateTime
    started_at: ISODateTime | None
    finished_at: ISODateTime | None


class ResearchJobEventOut(Out):
    id: int
    level: str
    step: str
    message: str
    progress_percent: int | None
    created_at: ISODateTime


class JobEventsResponse(Out):
    items: list[ResearchJobEventOut]


class JobResultEntity(Out):
    entity_type: str
    entity_id: int
    action: str
    label: str
    exists: bool
    score: int | None
    subtitle: str | None


class JobResults(Out):
    companies: list[JobResultEntity]
    contacts: list[JobResultEntity]
    opportunities: list[JobResultEntity]


class LedgerEntryOut(Out):
    id: str
    url: str
    title: str | None
    kinds: list[str]
    source_type: str
    page_age: str | None
    retrieved_at: str
    snippets: list[str]


class JobUsage(Out):
    model: str | None
    input_tokens: int
    output_tokens: int
    cache_creation_input_tokens: int
    cache_read_input_tokens: int
    web_search_requests: int
    web_fetch_requests: int
    estimated_cost_usd: float | None


class ResearchJobDetail(ResearchJobSummary):
    classification: Classification
    pending_tasks: list[str]
    warnings: list[str]
    attempts: int
    cancel_requested: bool
    events: list[ResearchJobEventOut]
    results: JobResults
    usage: JobUsage
    report_company: str | None
    report_people: str | None
    ledger: list[LedgerEntryOut]


class CreateResearchJobsRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    text: str = Field(max_length=200_000)


class SkippedLine(Out):
    line_number: int
    text: str
    reason: str
    existing_job_id: int | None


class CreateResearchJobsResponse(Out):
    batch_id: str
    jobs: list[ResearchJobSummary]
    skipped: list[SkippedLine]


class ClassifyRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    text: str = Field(max_length=200_000)


class ClassifiedLine(Out):
    line_number: int
    text: str
    input_type: str | None
    candidates: list[str]
    extracted: Classification


class ClassifyResponse(Out):
    lines: list[ClassifiedLine]
