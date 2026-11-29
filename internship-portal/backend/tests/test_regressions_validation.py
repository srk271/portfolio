"""Regression tests for verified review findings in deterministic validation (findings #1-#5, #14).

Each test reproduces the exact exploit scenario from the review: before the fix the fabricated or unproven value
was saved as verified/estimated; after the fix it is dropped, nulled or downgraded and a warning is recorded.
"""

from __future__ import annotations

from datetime import date

from app.research.ledger import SourceLedger
from app.research.schemas import CompanyExtraction, OpportunityX, PeopleExtraction
from app.research.validate import VContext, validate_company_extraction, validate_opportunity, validate_people
from app.services.normalize import canonical_linkedin_profile_url, linkedin_profile_slug, normalize_url
from tests.conftest import make_settings

COMPANY = "acme.test"


# --- synthetic SDK-shaped tool results ------------------------------------------------------------------------

def _fetch(url: str, title: str, text: str) -> dict:
    return {"type": "web_fetch_tool_result", "tool_use_id": "t", "content": {
        "type": "web_fetch_result", "url": url, "retrieved_at": "2026-11-28T10:00:00Z",
        "content": {"type": "document", "title": title, "source": {"type": "text", "media_type": "text/plain",
                                                                   "data": text}}}}


def _search(*results: tuple[str, str]) -> dict:
    return {"type": "web_search_tool_result", "tool_use_id": "s", "content": [
        {"type": "web_search_result", "url": u, "title": t, "page_age": None, "encrypted_content": "x"}
        for u, t in results]}


def _ledger(*blocks: dict) -> SourceLedger:
    led = SourceLedger()
    led.ingest([{"content": list(blocks)}], "research_people")
    return led


def _v(tmp_path, led: SourceLedger, input_type: str = "company_name") -> VContext:
    return VContext(ledger=led, settings=make_settings(tmp_path), today=date(2026, 11, 28), input_type=input_type)


def _person(**kw) -> dict:
    base = {"full_name": "Rahul Shah", "designation": "Vice President", "role_evidence_source_ids": ["S1"],
            "email": "", "email_status": "not_available", "relevance_score": 8}
    base.update(kw)
    return base


def _people(v: VContext, people: list[dict], pattern: dict | None = None, domain: str | None = COMPANY):
    ex = PeopleExtraction.model_validate({"people": people, "email_pattern": pattern or {}})
    return validate_people(ex, v, domain)


TEAM_TEXT = ("Our team\nRahul Shah - Vice President, M&A, Mumbai\nÁnita Rão - Director, Corporate Finance\n"
             "Anil Sharma - Analyst. Email: a.sharma@acme.test.au\nRohit Verma - Associate. Email: rverma@acme.test\n"
             "Priya Mehta - Associate\nFounded on 2025-01-15. Mumbai office: +91 22 4000 1234\n")


def _team_ledger() -> SourceLedger:
    return _ledger(_fetch("https://www.acme.test/team", "Our Team | Acme", TEAM_TEXT),
                   _search(("https://www.linkedin.com/in/someone-else-9z", "Someone Else - Analyst | LinkedIn"),
                           ("https://www.linkedin.com/in/rahul-shah-acme", "Rahul Shah - VP - Acme | LinkedIn")))


# --- #1 fabricated people / LinkedIn / opportunities -----------------------------------------------------------

def test_fabricated_person_citing_real_team_page_is_dropped(tmp_path):
    v = _v(tmp_path, _team_ledger())
    out = _people(v, [_person(full_name="Totally Invented Person"), _person(full_name="Rahul Shah"),
                      _person(full_name="Anita Rao"),  # accents folded: the page says "Ánita Rão"
                      _person(full_name="Rahul Verma")])  # first and last names both on the page, never together
    assert [p.data["full_name"] for p in out] == ["Rahul Shah", "Anita Rao"]
    warnings = " | ".join(v.warnings)
    assert "Dropped Totally Invented Person: their name does not appear in any cited source" in warnings
    assert "Dropped Rahul Verma: their name does not appear in any cited source" in warnings


def test_fabricated_submitted_person_gets_pending_task(tmp_path):
    v = _v(tmp_path, _team_ledger())
    assert _people(v, [_person(full_name="Imaginary Founder", is_submitted_person=True)]) == []
    assert v.pending == ["Could not confirm Imaginary Founder's current role from public sources."]


def test_role_ids_keep_only_sources_that_name_the_person(tmp_path):
    led = _ledger(_fetch("https://www.acme.test/team", "Team", TEAM_TEXT),
                  _fetch("https://www.acme.test/about", "About", "Acme is a Mumbai boutique."))
    v = _v(tmp_path, led)
    out = _people(v, [_person(role_evidence_source_ids=["S2", "S1"])])
    assert out[0].role_ids == ["S1"] and out[0].data["source_url"] == "https://www.acme.test/team"


def test_linkedin_entry_of_someone_else_is_not_attached(tmp_path):
    v = _v(tmp_path, _team_ledger())
    out = _people(v, [_person(linkedin_source_id="S2")])  # S2 = linkedin.com/in/someone-else-9z
    assert out[0].data["linkedin_url"] is None and out[0].data["linkedin_slug"] is None and out[0].linkedin_id is None
    assert any("Ignored LinkedIn URL for Rahul Shah: the profile does not match their name" in w for w in v.warnings)
    v2 = _v(tmp_path, _team_ledger())
    ok = _people(v2, [_person(linkedin_source_id="S3")])
    assert ok[0].data["linkedin_slug"] == "rahul-shah-acme"


def test_opportunity_title_not_in_evidence_is_unverified(tmp_path):
    led = _ledger(_fetch("https://www.acme.test/careers", "Careers | Acme",
                         "Careers at Acme\nSummer Analyst Programme 2027 (M&A), Mumbai. Apply now.\n"))
    v = _v(tmp_path, led)
    fake = validate_opportunity(OpportunityX(title="Equity Research Intern", role_family="target",
                                             status="currently_open", source_ids=["S1"], relevance_score=9),
                                COMPANY, None, v)
    assert fake.data["status"] == "unverified"
    assert any("'Equity Research Intern': the title does not appear in its sources; status set to Unverified" in w
               for w in v.warnings)
    real = validate_opportunity(OpportunityX(title="Summer Analyst Programme 2027 – M&A", role_family="target",
                                             status="currently_open", source_ids=["S1"], relevance_score=9),
                                COMPANY, None, v)
    assert real.data["status"] == "currently_open"


# --- #2 exact email matching -------------------------------------------------------------------------------------

def test_email_must_match_exactly_not_as_substring(tmp_path):
    v = _v(tmp_path, _team_ledger())
    out = _people(v, [_person(full_name="Anil Sharma", email="a.sharma@acme.test", email_status="verified",
                              email_source_ids=["S1"]),  # page shows a.sharma@acme.test.au
                      _person(full_name="Rohit Verma", email="verma@acme.test", email_status="verified",
                              email_source_ids=["S1"])])  # page shows rverma@acme.test
    assert [p.data["professional_email"] for p in out] == [None, None]
    assert [p.data["email_status"] for p in out] == ["not_available", "not_available"]
    v2 = _v(tmp_path, _team_ledger())
    good = _people(v2, [_person(full_name="Rohit Verma", email="RVerma@acme.test", email_status="verified",
                                email_source_ids=["S1"])])
    assert good[0].data["professional_email"] == "rverma@acme.test" and good[0].data["email_status"] == "verified"


def test_pattern_example_must_match_exactly(tmp_path):
    v = _v(tmp_path, _team_ledger())
    pattern = {"pattern": "{last}@acme.test", "domain": COMPANY, "evidence_example": "verma@acme.test",
               "evidence_source_ids": ["S1"]}
    out = _people(v, [_person(full_name="Priya Mehta", email="mehta@acme.test", email_status="estimated")], pattern)
    assert out[0].data["professional_email"] is None and out[0].data["email_status"] == "not_available"
    assert any("example verma@acme.test not found" in w for w in v.warnings)


# --- #3 email pattern domain ---------------------------------------------------------------------------------------

def test_freemail_pattern_never_yields_an_estimate(tmp_path):
    led = _ledger(_fetch("https://www.acme.test/team", "Team", TEAM_TEXT + "Write to acmecapital@gmail.com\n"))
    v = _v(tmp_path, led)
    pattern = {"pattern": "{first}@gmail.com", "domain": "gmail.com", "evidence_example": "acmecapital@gmail.com",
               "evidence_source_ids": ["S1"]}
    out = _people(v, [_person(full_name="Priya Mehta", email="priya@gmail.com", email_status="estimated")], pattern)
    assert out[0].data["professional_email"] is None and out[0].data["email_status"] == "not_available"
    assert any("Ignored email pattern '{first}@gmail.com'" in w for w in v.warnings)


def test_pattern_on_another_company_domain_rejected_subdomain_allowed(tmp_path):
    led = _ledger(_fetch("https://www.acme.test/team", "Team",
                         TEAM_TEXT + "Partner desk: rahul@othercorp.test, anita@in.acme.test\n"))
    v = _v(tmp_path, led)
    other = {"pattern": "{first}@othercorp.test", "domain": "othercorp.test", "evidence_example": "rahul@othercorp.test",
             "evidence_source_ids": ["S1"]}
    out = _people(v, [_person(full_name="Priya Mehta", email_status="estimated")], other)
    assert out[0].data["email_status"] == "not_available"
    v2 = _v(tmp_path, led)
    sub = {"pattern": "{first}@in.acme.test", "domain": "in.acme.test", "evidence_example": "anita@in.acme.test",
           "evidence_source_ids": ["S1"]}
    out2 = _people(v2, [_person(full_name="Priya Mehta", email_status="estimated")], sub)
    assert out2[0].data["professional_email"] == "priya@in.acme.test" and out2[0].data["email_status"] == "estimated"
    v3 = _v(tmp_path, led)
    out3 = _people(v3, [_person(full_name="Priya Mehta", email_status="estimated")], sub, domain=None)
    assert out3[0].data["email_status"] == "not_available"  # no company domain -> no pattern can be proven


# --- #4 phone digits -------------------------------------------------------------------------------------------------

def test_phone_padded_from_a_date_is_rejected(tmp_path):
    v = _v(tmp_path, _team_ledger())
    out = _people(v, [_person(phone="+91 99 2025 0115", phone_source_ids=["S1"]),  # page shows 2025-01-15
                      _person(full_name="Anita Rao", phone="4000 1234", phone_source_ids=["S1"])])  # truncated
    assert out[0].data["phone"] is None and out[0].data["phone_status"] == "not_available"
    assert out[1].data["phone"] is None


def test_phone_country_code_difference_allowed_and_page_digits_stored(tmp_path):
    led = _ledger(_fetch("https://www.acme.test/team", "Team", TEAM_TEXT.replace("+91 22 4000 1234", "022 4000 1234")))
    v = _v(tmp_path, led)
    out = _people(v, [_person(phone="+91 22 4000 1234", phone_source_ids=["S1"])])
    assert out[0].data["phone"] == "02240001234" and out[0].data["phone_status"] == "verified"
    v2 = _v(tmp_path, _team_ledger())
    out2 = _people(v2, [_person(phone="022-4000-1234", phone_source_ids=["S1"])])
    assert out2[0].data["phone"] == "+912240001234"


# --- #5 hiring status ----------------------------------------------------------------------------------------------

def _company_extraction(hiring_status: str, opportunities: list[dict], hiring_sources: list[str] | None = None) -> dict:
    fact_sources = [{"field": "official_name", "source_ids": ["S1"]}]
    if hiring_sources is not None:
        fact_sources.append({"field": "hiring_status", "source_ids": hiring_sources})
    return {"target_resolution": {"status": "resolved", "note": "", "candidates": []},
            "companies": [{"is_primary": True, "official_name": "Acme Advisors", "website": "https://www.acme.test",
                           "hiring_status": hiring_status, "fact_sources": fact_sources,
                           "opportunities": opportunities}],
            "submitted_person": {}, "similar_companies": [], "research_summary": "", "pending_tasks": []}


def _careers_ledger() -> SourceLedger:
    led = SourceLedger()
    led.ingest([{"content": [
        _fetch("https://www.acme.test/careers", "Careers | Acme",
               "Careers at Acme\nSummer Analyst Programme 2027 (M&A), Mumbai. Apply now.\nWe are hiring a Receptionist."),
        _search(("https://www.linkedin.com/jobs/view/m-a-intern-3912345678", "M&A Intern - Acme | LinkedIn"))]}],
        "research_company")
    return led


def test_actively_hiring_without_surviving_open_target_opening_becomes_unknown(tmp_path):
    v = _v(tmp_path, _careers_ledger())
    opps = [{"title": "Equity Research Intern", "role_family": "target", "status": "currently_open",
             "source_ids": ["S1"]},  # title not on the page -> Unverified
            {"title": "M&A Intern", "role_family": "target", "status": "currently_open",
             "source_ids": ["S2"]},  # LinkedIn only -> Unverified
            {"title": "Ghost Intern", "role_family": "target", "status": "currently_open", "source_ids": ["S99"]}]
    cv = validate_company_extraction(CompanyExtraction.model_validate(_company_extraction("actively_hiring_interns", opps)),
                                     v, discovery=False)
    assert cv.primary.data["hiring_status"] == "unknown"
    assert any("Hiring status set to Unknown" in w for w in v.warnings)


def test_actively_hiring_kept_with_evidenced_open_target_opening(tmp_path):
    v = _v(tmp_path, _careers_ledger())
    opps = [{"title": "Summer Analyst Programme 2027 – M&A", "role_family": "target", "status": "currently_open",
             "source_ids": ["S1"]}]
    cv = validate_company_extraction(CompanyExtraction.model_validate(_company_extraction("actively_hiring_interns", opps)),
                                     v, discovery=False)
    assert cv.primary.data["hiring_status"] == "actively_hiring_interns"
    assert cv.primary.fact_sources["hiring_status"] == ["S1"]


def test_other_hiring_status_requires_a_hiring_status_source(tmp_path):
    v = _v(tmp_path, _careers_ledger())
    cv = validate_company_extraction(CompanyExtraction.model_validate(_company_extraction("hiring_other_roles", [])),
                                     v, discovery=False)
    assert cv.primary.data["hiring_status"] == "unknown"
    v2 = _v(tmp_path, _careers_ledger())
    cv2 = validate_company_extraction(
        CompanyExtraction.model_validate(_company_extraction("hiring_other_roles", [], hiring_sources=["S1"])),
        v2, discovery=False)
    assert cv2.primary.data["hiring_status"] == "hiring_other_roles"


# --- #14 old-style LinkedIn URLs -------------------------------------------------------------------------------------

def test_pub_linkedin_urls_keep_namesakes_apart():
    a = "https://www.linkedin.com/pub/priya-mehta/12/345/678"
    b = "https://in.linkedin.com/pub/priya-mehta/aa/bbb/ccc/"
    assert linkedin_profile_slug(a) == "pub/priya-mehta/12/345/678"
    assert linkedin_profile_slug(b) == "pub/priya-mehta/aa/bbb/ccc"
    assert normalize_url(a) != normalize_url(b)
    assert normalize_url(a) == "https://linkedin.com/pub/priya-mehta/12/345/678"
    assert canonical_linkedin_profile_url(linkedin_profile_slug(a)) == a
    assert linkedin_profile_slug("https://www.linkedin.com/pub/dir/Priya/Mehta") is None  # directory, not a profile
    assert linkedin_profile_slug("https://www.linkedin.com/in/Priya-Mehta-3B1A92/") == "priya-mehta-3b1a92"
