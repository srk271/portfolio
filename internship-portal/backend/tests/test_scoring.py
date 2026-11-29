"""Scoring rubric (RESEARCH_ENGINE.md §9)."""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace as NS

from app.db import utcnow
from app.models import Company, Contact
from app.services.scoring import (
    clamp_score,
    compute_priority,
    is_shortlisted,
    opportunity_score,
    recompute_top_contacts,
    round_half_up,
)


def _company(**kw):
    base = dict(domain_fit_score=9, runs_internship_program="yes", india_presence="india_office",
                research_depth="full", domain_fit_explanation="M&A boutique. Other text.")
    base.update(kw)
    return NS(**base)


def test_worked_example_is_9():
    company = _company()
    opps = [NS(shortlisted=True, status="currently_open"), NS(shortlisted=False, status="closed")]
    contacts = [NS(relevance_score=8, email_status="public_unverified"), NS(relevance_score=6, email_status="not_available")]
    score, explanation = compute_priority(company, contacts, opps)
    assert score == 9  # 0.4*9 + 0.25*10 + 0.15*10 + 0.2*9 = 9.4
    assert explanation.startswith("Domain fit 9/10 (M&A boutique). Internships: Currently Open. India: India office.")
    assert "Contacts: 2 (best 8/10, public email available)." in explanation


def test_light_formula_and_null_fit():
    light = _company(research_depth="light", domain_fit_score=8, india_presence="unknown", runs_internship_program="unknown")
    score, _ = compute_priority(light, [], [])
    assert score == round_half_up(0.5 * 8 + 0.3 * 2 + 0.2 * 5) == 6
    assert compute_priority(_company(research_depth="light", domain_fit_score=None), [], []) == (None, None)
    full_no_contacts, expl = compute_priority(_company(domain_fit_score=None, india_presence="none_found",
                                                       runs_internship_program="no"), [], [])
    assert full_no_contacts == round_half_up(0.4 * 5 + 0.25 * 2 + 0.15 * 3 + 0) == 3
    assert "not yet researched" in expl


def test_shortlist_cutoff_and_clamping():
    assert opportunity_score(4.6, "target") == 5 and is_shortlisted(5)
    assert opportunity_score(4.4, "target") == 4 and not is_shortlisted(4)
    assert opportunity_score(9, "excluded") == 4 and not is_shortlisted(4)
    assert clamp_score(14) == 10 and clamp_score(-3) == 0 and clamp_score("abc") is None
    assert round_half_up(9.5) == 10 and round_half_up(8.5) == 9


def test_top3_ordering(db):
    co = Company(name="X", normalized_name="x")
    db.add(co)
    db.flush()
    now = utcnow()

    def add(name, rel, email="not_available", submitted=False, status="not_contacted", age=0):
        c = Contact(company_id=co.id, full_name=name, normalized_name=name.lower(), relevance_score=rel,
                    email_status=email, professional_email=None if email == "not_available" else f"{name}@x.test",
                    email_pattern="{first}@x.test" if email == "estimated" else None,
                    email_source_url="https://x.test" if email != "not_available" else None,
                    is_submitted_input=submitted, outreach_status=status, source_url="https://x.test",
                    last_verified_at=now - timedelta(days=age))
        db.add(c)
        return c

    a = add("a", 8, "estimated")
    b = add("b", 8, "verified")
    c = add("c", 9, status="do_not_contact")
    d = add("d", 6, submitted=True)
    e = add("e", 6)
    f = add("f", 4)
    recompute_top_contacts(db, co)
    assert (b.recommended_rank, a.recommended_rank, d.recommended_rank) == (1, 2, 3)
    assert c.recommended_rank is None and e.recommended_rank is None and f.recommended_rank is None
    assert (b.outreach_priority, d.outreach_priority, e.outreach_priority, f.outreach_priority) == (
        "high", "medium", "medium", "low")
