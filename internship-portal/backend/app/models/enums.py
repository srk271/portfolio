"""All enumerations from DATABASE.md §2. Values are stored lowercase."""

from __future__ import annotations

from enum import StrEnum


class InputType(StrEnum):
    linkedin_profile_url = "linkedin_profile_url"
    linkedin_job_url = "linkedin_job_url"
    linkedin_company_url = "linkedin_company_url"
    job_posting_url = "job_posting_url"
    careers_page_url = "careers_page_url"
    company_website = "company_website"
    other_url = "other_url"
    company_name = "company_name"
    person_name = "person_name"
    role_title = "role_title"
    free_text = "free_text"


URL_INPUT_TYPES = {
    InputType.linkedin_profile_url,
    InputType.linkedin_job_url,
    InputType.linkedin_company_url,
    InputType.job_posting_url,
    InputType.careers_page_url,
    InputType.company_website,
    InputType.other_url,
}


class ClassificationMethod(StrEnum):
    rule = "rule"
    llm = "llm"


class ResearchMode(StrEnum):
    target = "target"
    discovery = "discovery"


class JobOrigin(StrEnum):
    user = "user"
    queue = "queue"
    rerun = "rerun"
    scheduled = "scheduled"


class JobStatus(StrEnum):
    queued = "queued"
    running = "running"
    succeeded = "succeeded"
    partial = "partial"
    failed = "failed"
    cancelled = "cancelled"


ACTIVE_JOB_STATUSES = (JobStatus.queued, JobStatus.running)
TERMINAL_JOB_STATUSES = (JobStatus.succeeded, JobStatus.partial, JobStatus.failed, JobStatus.cancelled)


class JobStep(StrEnum):
    queued = "queued"
    classify = "classify"
    research_company = "research_company"
    structure_company = "structure_company"
    save_company = "save_company"
    research_people = "research_people"
    structure_people = "structure_people"
    save_people = "save_people"
    prioritize = "prioritize"
    queue_similar = "queue_similar"
    finalize = "finalize"


class EventLevel(StrEnum):
    info = "info"
    warning = "warning"
    error = "error"


class QueueStatus(StrEnum):
    pending = "pending"
    queued = "queued"
    done = "done"
    dismissed = "dismissed"


class ResultAction(StrEnum):
    created = "created"
    updated = "updated"
    unchanged = "unchanged"


class HiringStatus(StrEnum):
    actively_hiring_interns = "actively_hiring_interns"
    hiring_other_roles = "hiring_other_roles"
    no_relevant_openings = "no_relevant_openings"
    unknown = "unknown"


class IndiaPresence(StrEnum):
    india_office = "india_office"
    india_remote_or_covering = "india_remote_or_covering"
    none_found = "none_found"
    unknown = "unknown"


class ResearchDepth(StrEnum):
    full = "full"
    light = "light"


class Tristate(StrEnum):
    yes = "yes"
    no = "no"
    unknown = "unknown"


class OpportunityDomain(StrEnum):
    investment_banking = "investment_banking"
    m_and_a = "m_and_a"
    private_equity = "private_equity"
    venture_capital = "venture_capital"
    consulting = "consulting"
    strategy = "strategy"
    corporate_finance = "corporate_finance"
    equity_research = "equity_research"
    financial_advisory = "financial_advisory"
    transaction_advisory = "transaction_advisory"
    asset_management = "asset_management"
    other_finance = "other_finance"


class DomainGroup(StrEnum):
    finance = "finance"
    m_and_a = "m_and_a"
    private_equity = "private_equity"
    consulting = "consulting"
    strategy = "strategy"


DOMAIN_GROUPS: dict[DomainGroup, list[OpportunityDomain]] = {
    DomainGroup.finance: [
        OpportunityDomain.investment_banking,
        OpportunityDomain.corporate_finance,
        OpportunityDomain.equity_research,
        OpportunityDomain.financial_advisory,
        OpportunityDomain.asset_management,
        OpportunityDomain.other_finance,
    ],
    DomainGroup.m_and_a: [OpportunityDomain.m_and_a, OpportunityDomain.transaction_advisory],
    DomainGroup.private_equity: [OpportunityDomain.private_equity, OpportunityDomain.venture_capital],
    DomainGroup.consulting: [OpportunityDomain.consulting],
    DomainGroup.strategy: [OpportunityDomain.strategy],
}


class OpportunityStatus(StrEnum):
    currently_open = "currently_open"
    not_yet_open = "not_yet_open"
    closed = "closed"
    unverified = "unverified"
    networking_only = "networking_only"


CONFIRMED_OPP_STATUSES = {
    OpportunityStatus.currently_open,
    OpportunityStatus.not_yet_open,
    OpportunityStatus.closed,
    OpportunityStatus.networking_only,
}


class RoleFamily(StrEnum):
    target = "target"
    adjacent = "adjacent"
    excluded = "excluded"


class InternshipSeason(StrEnum):
    summer = "summer"
    winter = "winter"
    off_cycle = "off_cycle"
    rolling = "rolling"
    unspecified = "unspecified"


class Accessibility(StrEnum):
    india = "india"
    international_accessible = "international_accessible"
    international_restricted = "international_restricted"


class ApplicationStatus(StrEnum):
    not_applied = "not_applied"
    saved = "saved"
    applied = "applied"
    interviewing = "interviewing"
    offer = "offer"
    rejected = "rejected"
    withdrawn = "withdrawn"


class VerificationStatus(StrEnum):
    verified = "verified"
    public_unverified = "public_unverified"
    estimated = "estimated"
    not_available = "not_available"


EMAIL_RANK = {
    VerificationStatus.verified: 4,
    VerificationStatus.public_unverified: 3,
    VerificationStatus.estimated: 2,
    VerificationStatus.not_available: 1,
}


class RoleCategory(StrEnum):
    investment_banking = "investment_banking"
    m_and_a = "m_and_a"
    private_equity = "private_equity"
    venture_capital = "venture_capital"
    consulting = "consulting"
    strategy = "strategy"
    corporate_finance = "corporate_finance"
    investment_management = "investment_management"
    equity_research = "equity_research"
    talent_acquisition = "talent_acquisition"
    leadership = "leadership"
    other = "other"


class Seniority(StrEnum):
    analyst = "analyst"
    associate = "associate"
    manager = "manager"
    vp = "vp"
    director = "director"
    partner = "partner"
    founder = "founder"
    hr_ta = "hr_ta"
    other = "other"


class Confidence(StrEnum):
    high = "high"
    medium = "medium"
    low = "low"


class OutreachPriority(StrEnum):
    high = "high"
    medium = "medium"
    low = "low"


class OutreachStatus(StrEnum):
    not_contacted = "not_contacted"
    planned = "planned"
    contacted = "contacted"
    replied = "replied"
    meeting_scheduled = "meeting_scheduled"
    not_interested = "not_interested"
    do_not_contact = "do_not_contact"


class EmailStatus(StrEnum):
    draft = "draft"
    approved = "approved"
    sent = "sent"
    replied = "replied"
    no_response = "no_response"
    bounced = "bounced"
    declined = "declined"
    opted_out = "opted_out"


class RelationshipStatus(StrEnum):
    cold = "cold"
    contacted = "contacted"
    engaged = "engaged"
    warm = "warm"
    referral_offered = "referral_offered"
    closed = "closed"


class MessageDirection(StrEnum):
    outbound = "outbound"
    inbound = "inbound"


class MessageKind(StrEnum):
    initial = "initial"
    follow_up_1 = "follow_up_1"
    follow_up_2 = "follow_up_2"
    reply = "reply"
    note = "note"


class MessageStatus(StrEnum):
    draft = "draft"
    approved = "approved"
    sent = "sent"
    received = "received"
    logged = "logged"


class EntityType(StrEnum):
    company = "company"
    contact = "contact"
    opportunity = "opportunity"


class ChangeSource(StrEnum):
    research = "research"
    user = "user"
    system = "system"


class SourceType(StrEnum):
    official_site = "official_site"
    careers_page = "careers_page"
    job_board = "job_board"
    news = "news"
    linkedin_search_result = "linkedin_search_result"
    directory = "directory"
    filing = "filing"
    user_input = "user_input"
    other = "other"


class ActivityKind(StrEnum):
    job_submitted = "job_submitted"
    job_started = "job_started"
    job_finished = "job_finished"
    job_cancelled = "job_cancelled"
    job_requeued = "job_requeued"
    queue_item_added = "queue_item_added"
    queue_item_run = "queue_item_run"
    queue_item_dismissed = "queue_item_dismissed"
    record_updated = "record_updated"
    record_deleted = "record_deleted"
    export_generated = "export_generated"
    outreach_logged = "outreach_logged"
