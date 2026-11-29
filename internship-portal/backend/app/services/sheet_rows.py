"""Single source of truth for the export sheets and their column order (DATABASE.md §6).

Reused unchanged by the Phase 6 Google Sheets sync.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import case, select
from sqlalchemy.orm import Session, selectinload

from app.models import Company, Contact, Opportunity, OutreachMessage, OutreachThread, ResearchJob, ResearchJobResult
from app.models.labels import (
    DOMAIN_LABELS,
    EMAIL_STATUS_LABELS,
    HIRING_STATUS_LABELS,
    INPUT_TYPE_LABELS,
    JOB_STATUS_LABELS,
    MESSAGE_KIND_LABELS,
    OPPORTUNITY_STATUS_LABELS,
    OUTREACH_PRIORITY_LABELS,
    OUTREACH_STATUS_LABELS,
    RELATIONSHIP_LABELS,
    VERIFICATION_LABELS,
    label,
)


@dataclass
class ColumnSpec:
    header: str
    width: int
    kind: str = "text"  # text | wrap | link | mailto | date | datetime | int | date_or_text
    rule: str | None = None  # SCORE | VERIFICATION | OPP_STATUS | JOB_STATUS | OUTREACH


@dataclass
class SheetData:
    name: str
    columns: list[ColumnSpec]
    rows: list[list[Any]] = field(default_factory=list)

    @property
    def headers(self) -> list[str]:
        return [c.header for c in self.columns]


C = ColumnSpec

COMPANY_COLUMNS = [
    C("Company ID", 12), C("Company Name", 30), C("Official Website", 32, "link"), C("Industry", 24),
    C("Company Description", 60, "wrap"), C("Headquarters", 22), C("Office Locations", 30, "wrap"),
    C("Relevant Departments", 36, "wrap"), C("Hiring Status", 24), C("Internship Availability", 40, "wrap"),
    C("Careers Page", 32, "link"), C("Research Date", 14, "date"), C("Last Updated", 14, "date"),
    C("Priority Score", 10, "int", "SCORE"), C("Research Notes", 60, "wrap"),
]
CONTACT_COLUMNS = [
    C("Contact ID", 12), C("Full Name", 24), C("Company", 26), C("Designation", 28), C("Department", 22),
    C("LinkedIn URL", 36, "link"), C("Professional Email", 30, "mailto"), C("Contact Number", 18),
    C("Email Verification Status", 26, "text", "VERIFICATION"), C("Professional Background", 50, "wrap"),
    C("Location", 20), C("Relevance Score", 10, "int", "SCORE"), C("Outreach Priority", 16),
    C("Outreach Status", 18, "text", "OUTREACH"), C("Last Contacted", 14, "date"),
    C("Next Follow-up Date", 16, "date"), C("Source URL", 36, "link"),
]
OPPORTUNITY_COLUMNS = [
    C("Company", 26), C("Internship Title", 32), C("Domain", 20), C("Job Description", 60, "wrap"),
    C("Required Skills", 36, "wrap"), C("Qualifications", 40, "wrap"), C("Location", 20), C("Duration", 14),
    C("Stipend", 16), C("Application Deadline", 18, "date_or_text"), C("Application Link", 36, "link"),
    C("Hiring Status", 24, "text", "OPP_STATUS"), C("Relevance Score", 10, "int", "SCORE"),
    C("Last Verified Date", 16, "date"),
]
OUTREACH_COLUMNS = [
    C("Contact Name", 24), C("Company", 26), C("Designation", 26), C("Email Address", 30, "mailto"),
    C("Email Subject", 40, "wrap"), C("Initial Email Date", 14, "date"), C("Email Status", 14),
    C("Follow-up Count", 10, "int"), C("First Follow-up Date", 16, "date"), C("Second Follow-up Date", 16, "date"),
    C("Last Reply", 14, "date"), C("Next Action", 30, "wrap"), C("Relationship Status", 18),
    C("Communication History", 60, "wrap"),
]
HISTORY_COLUMNS = [
    C("Input Provided", 40, "wrap"), C("Input Type", 20), C("Research Date", 18, "datetime"),
    C("Companies Discovered", 36, "wrap"), C("Contacts Discovered", 40, "wrap"), C("Opportunities Found", 40, "wrap"),
    C("Research Summary", 60, "wrap"), C("Pending Tasks", 40, "wrap"), C("Research Status", 22, "text", "JOB_STATUS"),
]

SHEET_NAMES = ["Companies Database", "People and Contacts", "Internship Opportunities", "Email Outreach Tracker",
               "Research History"]


def _local_date(dt: datetime | None, tz: ZoneInfo) -> date | None:
    return dt.astimezone(tz).date() if dt else None


def _join(items) -> str:
    return "; ".join(str(i) for i in items or [] if i)


def _union(a: list, b: list) -> list:
    out, seen = [], set()
    for x in [*(a or []), *(b or [])]:
        k = str(x).strip().lower()
        if k and k not in seen:
            seen.add(k)
            out.append(x)
    return out


def companies_sheet(session: Session, tz: ZoneInfo) -> SheetData:
    rows = []
    for c in session.scalars(select(Company).order_by(Company.priority_score.desc().nulls_last(), Company.name)):
        notes = c.research_notes or ""
        if str(getattr(c.research_depth, "value", c.research_depth)) == "light":
            notes = "[Light research — full research pending] " + notes
        if c.notes:
            notes = f"{notes}\n\nMy notes: {c.notes}" if notes else f"My notes: {c.notes}"
        rows.append([
            f"CMP-{c.id:06d}", c.name, c.website, c.industry, c.description, c.headquarters,
            _join(c.office_locations), _join(_union(c.relevant_departments, c.finance_divisions)),
            label(HIRING_STATUS_LABELS, c.hiring_status), c.internship_availability, c.careers_url,
            _local_date(c.first_researched_at or c.created_at, tz), _local_date(c.updated_at, tz), c.priority_score,
            notes.strip() or None,
        ])
    return SheetData(SHEET_NAMES[0], COMPANY_COLUMNS, rows)


def contacts_sheet(session: Session, tz: ZoneInfo) -> SheetData:
    stmt = (select(Contact).join(Company, Contact.company_id == Company.id).options(selectinload(Contact.company))
            .order_by(Company.priority_score.desc().nulls_last(), Company.name,
                      Contact.recommended_rank.asc().nulls_last(), Contact.relevance_score.desc().nulls_last(),
                      Contact.id))
    rows = []
    for ct in session.scalars(stmt):
        bg = ct.background or ""
        if ct.previous_experience:
            bg += f"\nExperience: {_join(ct.previous_experience)}"
        if ct.education:
            bg += f"\nEducation: {_join(ct.education)}"
        prio = label(OUTREACH_PRIORITY_LABELS, ct.outreach_priority)
        if ct.recommended_rank:
            prio += f" (Top {ct.recommended_rank})"
        rows.append([
            f"CON-{ct.id:06d}", ct.full_name, ct.company.name, ct.designation, ct.department, ct.linkedin_url,
            ct.professional_email, ct.phone, label(VERIFICATION_LABELS, ct.email_status), bg.strip() or None,
            ct.location, ct.relevance_score, prio, label(OUTREACH_STATUS_LABELS, ct.outreach_status),
            ct.last_contacted_on, ct.next_follow_up_on, ct.source_url,
        ])
    return SheetData(SHEET_NAMES[1], CONTACT_COLUMNS, rows)


_STATUS_ORDER = {"currently_open": 0, "not_yet_open": 1, "unverified": 2, "networking_only": 3, "closed": 4}


def opportunities_sheet(session: Session, tz: ZoneInfo, include_unshortlisted: bool) -> SheetData:
    order = case(_STATUS_ORDER, value=Opportunity.status, else_=5)
    stmt = select(Opportunity).options(selectinload(Opportunity.company))
    if not include_unshortlisted:
        stmt = stmt.where(Opportunity.shortlisted.is_(True))
    stmt = stmt.order_by(order, Opportunity.deadline.asc().nulls_last(), Opportunity.relevance_score.desc().nulls_last(),
                         Opportunity.id)
    rows = []
    for o in session.scalars(stmt):
        quals = o.qualifications or ""
        if o.preferred_education:
            quals += f"\nPreferred education: {o.preferred_education}"
        rows.append([
            o.company.name, o.title, label(DOMAIN_LABELS, o.domain), o.description, _join(o.required_skills),
            quals.strip() or None, o.location, o.duration, o.stipend, o.deadline if o.deadline else o.deadline_text,
            o.application_url, label(OPPORTUNITY_STATUS_LABELS, o.status), o.relevance_score,
            _local_date(o.last_checked_at, tz),
        ])
    return SheetData(SHEET_NAMES[2], OPPORTUNITY_COLUMNS, rows)


def outreach_sheet(session: Session, tz: ZoneInfo) -> SheetData:
    stmt = (select(OutreachThread).options(selectinload(OutreachThread.contact).selectinload(Contact.company))
            .order_by(OutreachThread.updated_at.desc(), OutreachThread.id.desc()))
    rows = []
    for t in session.scalars(stmt):
        msgs = session.scalars(select(OutreachMessage).where(OutreachMessage.thread_id == t.id)
                               .order_by(OutreachMessage.occurred_at, OutreachMessage.id)).all()
        history = []
        for m in msgs:
            kind = str(getattr(m.kind, "value", m.kind))
            marker = "NOTE" if kind == "note" else ("IN" if str(getattr(m.direction, "value", m.direction)) == "inbound"
                                                   else "OUT")
            text = m.subject or (m.body or "")[:80]
            line = f"{_local_date(m.occurred_at, tz).isoformat()} {marker} {MESSAGE_KIND_LABELS.get(kind, kind)}"
            history.append(f"{line}: {text}" if text else line)
        action = t.next_action or ""
        if t.next_action_due_on:
            action += f" (due {t.next_action_due_on.isoformat()})"
        rows.append([
            t.contact.full_name, t.contact.company.name, t.contact.designation, t.email_address, t.subject,
            t.initial_sent_on, label(EMAIL_STATUS_LABELS, t.email_status), t.follow_up_count, t.first_follow_up_on,
            t.second_follow_up_on, t.last_reply_on, action.strip() or None,
            label(RELATIONSHIP_LABELS, t.relationship_status), "\n".join(history) or None,
        ])
    return SheetData(SHEET_NAMES[3], OUTREACH_COLUMNS, rows)


def history_sheet(session: Session, tz: ZoneInfo) -> SheetData:
    rows = []
    for j in session.scalars(select(ResearchJob).order_by(ResearchJob.created_at.desc(), ResearchJob.id.desc())):
        results = session.scalars(select(ResearchJobResult).where(ResearchJobResult.job_id == j.id)
                                  .order_by(ResearchJobResult.id)).all()
        by_type: dict[str, list[str]] = {"company": [], "contact": [], "opportunity": []}
        for r in results:
            by_type[str(getattr(r.entity_type, "value", r.entity_type))].append(r.entity_label)
        status = str(getattr(j.status, "value", j.status))
        summary = f"Failed: {j.error_message or j.error_code or 'unknown error'}" if status == "failed" else j.summary
        rows.append([
            j.input_text, label(INPUT_TYPE_LABELS, j.input_type), j.created_at, _join(by_type["company"]),
            _join(by_type["contact"]), _join(by_type["opportunity"]), summary,
            "\n".join(f"• {t}" for t in j.pending_tasks or []) or None, label(JOB_STATUS_LABELS, j.status),
        ])
    return SheetData(SHEET_NAMES[4], HISTORY_COLUMNS, rows)


def build_sheets(session: Session, include_unshortlisted: bool, tz: ZoneInfo) -> list[SheetData]:
    return [
        companies_sheet(session, tz),
        contacts_sheet(session, tz),
        opportunities_sheet(session, tz, include_unshortlisted),
        outreach_sheet(session, tz),
        history_sheet(session, tz),
    ]
