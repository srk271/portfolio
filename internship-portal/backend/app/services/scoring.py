"""Scoring and prioritisation (RESEARCH_ENGINE.md §9, ARCHITECTURE.md §7)."""

from __future__ import annotations

import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Company, Contact, Opportunity
from app.models.enums import (
    ChangeSource,
    EntityType,
    OutreachPriority,
    OutreachStatus,
    ResearchDepth,
    RoleFamily,
    VerificationStatus,
)
from app.models.labels import INDIA_PRESENCE_LABELS, OPPORTUNITY_STATUS_LABELS
from app.services.merge import set_field

INTERNSHIP_SIGNAL = {"currently_open": 10, "not_yet_open": 8, "unverified": 5, "networking_only": 4, "closed": 2}
INDIA_SIGNAL = {"india_office": 10, "india_remote_or_covering": 7, "unknown": 5, "none_found": 3}
CONTACTABILITY = {"verified": 3, "public_unverified": 2, "estimated": 1, "not_available": 0}
EXCLUDED_FROM_RANKING = {OutreachStatus.not_interested.value, OutreachStatus.do_not_contact.value}


def _v(x):
    return getattr(x, "value", x)


def round_half_up(x: float) -> int:
    return int(Decimal(str(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def clamp_score(x) -> int | None:
    """V13: int(round(x)) clamped to 0..10; None for non-numeric."""
    if x is None or x == "":
        return None
    try:
        v = round_half_up(float(x))
    except (TypeError, ValueError):
        return None
    return max(0, min(10, v))


def opportunity_score(raw, role_family) -> int | None:
    score = clamp_score(raw)
    if score is not None and _v(role_family) == RoleFamily.excluded.value:
        score = min(score, 4)
    return score


def is_shortlisted(score: int | None) -> bool:
    return score is not None and score >= 5


def _first_sentence(text: str | None) -> str:
    if not text:
        return ""
    m = re.match(r"(.+?[.!?])(\s|$)", text.strip())
    return (m.group(1) if m else text.strip()).rstrip(".")


def compute_priority(company: Company, contacts: list[Contact], opportunities: list[Opportunity]
                     ) -> tuple[int | None, str | None]:
    shortlisted = [o for o in opportunities if o.shortlisted]
    d_raw = company.domain_fit_score
    d = d_raw if d_raw is not None else 5
    if shortlisted:
        best = max(shortlisted, key=lambda o: INTERNSHIP_SIGNAL.get(_v(o.status), 0))
        i = INTERNSHIP_SIGNAL.get(_v(best.status), 0)
        best_label = OPPORTUNITY_STATUS_LABELS.get(_v(best.status), "none found")
    else:
        i = 5 if _v(company.runs_internship_program) == "yes" else 2
        best_label = "none found"
    a = INDIA_SIGNAL.get(_v(company.india_presence), 5)
    any_public = any(_v(c.email_status) in ("verified", "public_unverified") for c in contacts)
    scored = [c.relevance_score for c in contacts if c.relevance_score is not None]
    c_sig = 0
    if contacts:
        c_sig = min(10, (max(scored) if scored else 0) + (1 if any_public else 0))

    if _v(company.research_depth) == ResearchDepth.full.value:
        priority = round_half_up(0.40 * d + 0.25 * i + 0.15 * a + 0.20 * c_sig)
    else:
        if d_raw is None:
            return None, None
        priority = round_half_up(0.50 * d + 0.30 * i + 0.20 * a)
    priority = max(0, min(10, priority))

    fit = _first_sentence(company.domain_fit_explanation)
    fit_part = f"Domain fit {d}/10" + (f" ({fit})" if fit else "")
    n = len(contacts)
    if n:
        contact_part = f"{n} (best {max(scored) if scored else 0}/10" + (", public email available" if any_public else "") + ")"
    else:
        contact_part = "0 (not yet researched)"
    explanation = (f"{fit_part}. Internships: {best_label}. "
                   f"India: {INDIA_PRESENCE_LABELS.get(_v(company.india_presence), 'Unknown')}. Contacts: {contact_part}.")
    if len(explanation) > 300:
        explanation = explanation[:299] + "…"
    return priority, explanation


def recompute_company_priority(session: Session, company: Company, job_id: int | None = None) -> bool:
    if "priority_score" in (company.locked_fields or []):
        return False
    session.flush()
    contacts = list(session.scalars(select(Contact).where(Contact.company_id == company.id)))
    opps = list(session.scalars(select(Opportunity).where(Opportunity.company_id == company.id)))
    score, explanation = compute_priority(company, contacts, opps)
    changed = set_field(session, EntityType.company, company, "priority_score", score, ChangeSource.system, job_id)
    changed |= set_field(session, EntityType.company, company, "priority_explanation", explanation,
                         ChangeSource.system, job_id)
    return changed


def apply_shortlist(session: Session, opp: Opportunity, job_id: int | None = None) -> bool:
    if "shortlisted" in (opp.locked_fields or []):
        return False
    return set_field(session, EntityType.opportunity, opp, "shortlisted", is_shortlisted(opp.relevance_score),
                     ChangeSource.system, job_id)


def _rank_key(c: Contact):
    verified_at = c.last_verified_at.timestamp() if isinstance(c.last_verified_at, datetime) else 0
    return (
        -(c.relevance_score if c.relevance_score is not None else -1),
        -CONTACTABILITY.get(_v(c.email_status), 0),
        -(1 if c.is_submitted_input else 0),
        -verified_at,
        c.id,
    )


def recompute_top_contacts(session: Session, company: Company, job_id: int | None = None) -> None:
    session.flush()
    contacts = list(session.scalars(select(Contact).where(Contact.company_id == company.id)))
    ranked = sorted((c for c in contacts if _v(c.outreach_status) not in EXCLUDED_FROM_RANKING), key=_rank_key)
    ranks: dict[int, int] = {}
    for c in ranked:
        if len(ranks) >= 3:
            break
        if c.relevance_score is not None and c.relevance_score >= 5:
            ranks[c.id] = len(ranks) + 1
    for c in contacts:
        rank = ranks.get(c.id)
        rel = c.relevance_score if c.relevance_score is not None else -1
        if rank is not None and rel >= 7:
            prio = OutreachPriority.high
        elif rel >= 5:
            prio = OutreachPriority.medium
        else:
            prio = OutreachPriority.low
        if "recommended_rank" not in (c.locked_fields or []):
            set_field(session, EntityType.contact, c, "recommended_rank", rank, ChangeSource.system, job_id)
        if "outreach_priority" not in (c.locked_fields or []):
            set_field(session, EntityType.contact, c, "outreach_priority", prio, ChangeSource.system, job_id)


def contactability(status) -> int:
    return CONTACTABILITY.get(_v(status) or VerificationStatus.not_available.value, 0)
