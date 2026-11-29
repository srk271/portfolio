"""Value -> label mappings, identical to frontend/src/api/labels.ts (API.md §3.1)."""

from __future__ import annotations

INPUT_TYPE_LABELS = {
    "linkedin_profile_url": "LinkedIn profile URL", "linkedin_job_url": "LinkedIn job URL",
    "linkedin_company_url": "LinkedIn company URL", "job_posting_url": "Job posting URL",
    "careers_page_url": "Careers page URL", "company_website": "Company website", "other_url": "Other URL",
    "company_name": "Company name", "person_name": "Person name", "role_title": "Job role title",
    "free_text": "Free text",
}
JOB_STATUS_LABELS = {
    "queued": "Queued", "running": "Running", "succeeded": "Completed", "partial": "Completed with warnings",
    "failed": "Failed", "cancelled": "Cancelled",
}
JOB_STEP_LABELS = {
    "queued": "Waiting in queue", "classify": "Classifying input",
    "research_company": "Researching company & openings", "structure_company": "Structuring company findings",
    "save_company": "Saving company & openings", "research_people": "Finding relevant people",
    "structure_people": "Structuring people findings", "save_people": "Saving contacts",
    "prioritize": "Scoring & prioritising", "queue_similar": "Queueing similar companies", "finalize": "Finishing up",
}
JOB_ORIGIN_LABELS = {"user": "Submitted", "queue": "Research queue", "rerun": "Re-research", "scheduled": "Scheduled"}
HIRING_STATUS_LABELS = {
    "actively_hiring_interns": "Actively hiring interns", "hiring_other_roles": "Hiring (other roles)",
    "no_relevant_openings": "No relevant openings found", "unknown": "Unknown",
}
INDIA_PRESENCE_LABELS = {
    "india_office": "India office", "india_remote_or_covering": "Covers India / remote",
    "none_found": "No India presence found", "unknown": "Unknown",
}
RESEARCH_DEPTH_LABELS = {"full": "Full", "light": "Light (pending full research)"}
DOMAIN_LABELS = {
    "investment_banking": "Investment Banking", "m_and_a": "M&A", "private_equity": "Private Equity",
    "venture_capital": "Venture Capital", "consulting": "Consulting", "strategy": "Strategy",
    "corporate_finance": "Corporate Finance", "equity_research": "Equity Research",
    "financial_advisory": "Financial Advisory", "transaction_advisory": "Transaction Advisory",
    "asset_management": "Asset Management", "other_finance": "Other Finance",
}
DOMAIN_GROUP_LABELS = {
    "finance": "Finance", "m_and_a": "M&A", "private_equity": "PE / VC", "consulting": "Consulting",
    "strategy": "Strategy",
}
OPPORTUNITY_STATUS_LABELS = {
    "currently_open": "Currently Open", "not_yet_open": "Applications Not Yet Open", "closed": "Closed",
    "unverified": "Unverified", "networking_only": "Networking Opportunity Only",
}
SEASON_LABELS = {
    "summer": "Summer", "winter": "Winter", "off_cycle": "Off-cycle", "rolling": "Rolling / year-round",
    "unspecified": "Unspecified",
}
APPLICATION_STATUS_LABELS = {
    "not_applied": "Not applied", "saved": "Saved", "applied": "Applied", "interviewing": "Interviewing",
    "offer": "Offer", "rejected": "Rejected", "withdrawn": "Withdrawn",
}
VERIFICATION_LABELS = {
    "verified": "Verified", "public_unverified": "Publicly listed but unverified",
    "estimated": "Estimated", "not_available": "Not available",
}
ROLE_CATEGORY_LABELS = {
    "investment_banking": "Investment Banking", "m_and_a": "M&A", "private_equity": "Private Equity",
    "venture_capital": "Venture Capital", "consulting": "Consulting", "strategy": "Strategy / Corp Dev",
    "corporate_finance": "Corporate Finance / FP&A", "investment_management": "Investment / Asset Management",
    "equity_research": "Equity Research", "talent_acquisition": "Talent Acquisition / HR",
    "leadership": "Leadership / Founder", "other": "Other",
}
SENIORITY_LABELS = {
    "analyst": "Analyst", "associate": "Associate", "manager": "Manager / Consultant", "vp": "VP / Senior Manager",
    "director": "Director / Principal", "partner": "Partner / MD", "founder": "Founder / CXO",
    "hr_ta": "HR / Talent Acquisition", "other": "Other",
}
OUTREACH_PRIORITY_LABELS = {"high": "High", "medium": "Medium", "low": "Low"}
OUTREACH_STATUS_LABELS = {
    "not_contacted": "Not contacted", "planned": "Planned", "contacted": "Contacted", "replied": "Replied",
    "meeting_scheduled": "Meeting scheduled", "not_interested": "Not interested", "do_not_contact": "Do not contact",
}
EMAIL_STATUS_LABELS = {
    "draft": "Draft", "approved": "Approved", "sent": "Sent", "replied": "Replied", "no_response": "No response",
    "bounced": "Bounced", "declined": "Declined", "opted_out": "Opted out",
}
RELATIONSHIP_LABELS = {
    "cold": "Cold", "contacted": "Contacted", "engaged": "Engaged", "warm": "Warm",
    "referral_offered": "Referral offered", "closed": "Closed",
}
MESSAGE_KIND_LABELS = {
    "initial": "Initial email", "follow_up_1": "Follow-up 1", "follow_up_2": "Follow-up 2", "reply": "Reply",
    "note": "Note",
}
SOURCE_TYPE_LABELS = {
    "official_site": "Official site", "careers_page": "Careers page", "job_board": "Job board", "news": "News",
    "linkedin_search_result": "LinkedIn (search result)", "directory": "Directory", "filing": "Filing / regulator",
    "user_input": "User input", "other": "Other",
}


def label(mapping: dict[str, str], value) -> str:
    if value is None:
        return ""
    key = getattr(value, "value", value)
    return mapping.get(key, str(key))
