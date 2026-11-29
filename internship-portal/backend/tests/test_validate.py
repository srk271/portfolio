"""Anti-fabrication validation V1–V17 (RESEARCH_ENGINE.md §8)."""

from __future__ import annotations

from datetime import date

from app.research.ledger import SourceLedger
from app.research.schemas import CompanyExtraction, OpportunityX, PeopleExtraction
from app.research.validate import (
    VContext,
    apply_pattern,
    validate_company_extraction,
    validate_opportunity,
    validate_people,
    validate_website,
)
from tests.conftest import make_settings
from tests.fakes import load_json, message


PEOPLE_URL = "https://www.examplecapital.test/people"
TEAM_URL = "https://www.examplecapital.test/team"
# A fetched directory page that names every test person (role evidence must name the person, V6).
PEOPLE_TEXT = "People directory\n" + "\n".join(
    f"{n} — Analyst" for n in ["Rahul Shah", "Priya Mehta", "Test Person", "Other Person", "Third Person",
                               "Anjali Verma", "Madonna", "Careers Desk", "Low One", "Submitted Low",
                               *[f"Person {c}" for c in "ABCDEFGH"]])


def _people_page() -> dict:
    return {"content": [{"type": "web_fetch_tool_result", "tool_use_id": "t", "content": {
        "type": "web_fetch_result", "url": PEOPLE_URL, "retrieved_at": "2026-11-28T10:00:00Z",
        "content": {"type": "document", "title": "People | Example Capital Advisors",
                    "source": {"type": "text", "media_type": "text/plain", "data": PEOPLE_TEXT}}}}]}


def _ctx(tmp_path, input_type="company_name", input_url=None):
    led = SourceLedger()
    if input_url:
        led.add_user_input(input_url, "research_company")
    led.ingest([message("company_stage_a_1.json"), message("company_stage_a_2.json")], "research_company")
    led.ingest([message("people_stage_b.json")], "research_people")
    led.ingest([_people_page()], "research_people")  # S7 (S8 when an input URL is present)
    return VContext(ledger=led, settings=make_settings(tmp_path), today=date(2026, 11, 28), input_type=input_type,
                    input_url=input_url)


def _person(**kw):
    base = {"full_name": "Test Person", "designation": "Associate", "role_evidence_source_ids": ["S7"],
            "email": "", "email_status": "not_available", "relevance_score": 8}
    base.update(kw)
    return base


def _people(v, people, pattern=None):
    ex = PeopleExtraction.model_validate({"people": people, "email_pattern": pattern or {}})
    return validate_people(ex, v, "examplecapital.test")


def test_unsourced_person_dropped(tmp_path):
    v = _ctx(tmp_path)
    assert _people(v, [_person(full_name="Ghost", role_evidence_source_ids=["S77"])]) == []
    assert any("Dropped Ghost: no retrieved source" in w for w in v.warnings)


def test_user_input_only_person_dropped_even_if_submitted(tmp_path):
    url = "https://www.linkedin.com/in/someone-else-1a2b3c"
    v = _ctx(tmp_path, "linkedin_profile_url", url)
    uid = v.ledger.by_url(url).id
    out = _people(v, [_person(full_name="Someone Else", role_evidence_source_ids=[uid], linkedin_source_id=uid,
                              is_submitted_person=True)])
    assert out == []
    assert v.pending == ["Could not confirm Someone Else's current role from public sources."]


def test_submitted_person_keeps_user_given_linkedin(tmp_path):
    url = "https://www.linkedin.com/in/rahul-shah-77"
    v = _ctx(tmp_path, "linkedin_profile_url", url)
    team = v.ledger.by_url(TEAM_URL).id
    out = _people(v, [_person(full_name="Rahul Shah", role_evidence_source_ids=[team], linkedin_source_id="",
                              is_submitted_person=True)])
    assert out[0].data["linkedin_url"] == "https://www.linkedin.com/in/rahul-shah-77"


def test_linkedin_not_in_ledger_nulled(tmp_path):
    v = _ctx(tmp_path)
    out = _people(v, [_person(linkedin_source_id="S88"), _person(full_name="Priya Mehta", linkedin_source_id="S6")])
    assert out[0].data["linkedin_url"] is None and out[0].data["linkedin_slug"] is None
    assert out[1].data["linkedin_url"] is None  # S6 is not a linkedin.com/in/ URL


def test_email_not_in_source_text_rejected(tmp_path):
    v = _ctx(tmp_path)
    out = _people(v, [_person(email="test.person@examplecapital.test", email_status="verified",
                              email_source_ids=["S6"])])
    assert out[0].data["professional_email"] is None and out[0].data["email_status"] == "not_available"
    assert any("address not found in any retrieved source text" in w for w in v.warnings)


def test_verified_vs_public_email(tmp_path):
    v = _ctx(tmp_path)
    out = _people(v, [_person(full_name="Rahul Shah", email="RAHUL.SHAH@examplecapital.test",
                              email_status="public_unverified", email_source_ids=[])])
    # found verbatim (case-insensitive) on the company's own site -> verified, source located by search
    assert out[0].data["email_status"] == "verified"
    assert out[0].data["email_source_url"] == "https://www.examplecapital.test/team"
    v2 = _ctx(tmp_path)
    out2 = _people(v2, [_person(full_name="Careers Desk", email="careers@examplecapital.test", email_status="verified",
                                email_source_ids=["S4"])])
    assert out2[0].data["email_status"] == "verified"


def test_estimated_email_recomputed_from_pattern(tmp_path):
    v = _ctx(tmp_path)
    pattern = {"pattern": "{f}{last}@examplecapital.test", "domain": "examplecapital.test",
               "evidence_example": "rshah@examplecapital.test", "evidence_source_ids": ["S6"]}
    # example 'rshah@' is not in any source text -> pattern rejected -> no estimate
    out = _people(v, [_person(email="tperson@examplecapital.test", email_status="estimated")], pattern)
    assert out[0].data["email_status"] == "not_available"
    assert any("not found in any retrieved source text" in w for w in v.warnings)

    v = _ctx(tmp_path)
    good = {"pattern": "{first}.{last}@examplecapital.test", "domain": "examplecapital.test",
            "evidence_example": "rahul.shah@examplecapital.test", "evidence_source_ids": ["S6"]}
    out = _people(v, [_person(full_name="Dr. Anjali Ver-ma", email="whatever@examplecapital.test",
                              email_status="estimated"),
                      _person(full_name="Madonna", email="", email_status="estimated")], good)
    assert out[0].data["professional_email"] == "anjali.verma@examplecapital.test"
    assert out[0].data["email_status"] == "estimated"
    assert out[0].data["email_pattern"] == "{first}.{last}@examplecapital.test"
    assert out[0].data["email_source_url"] == "https://www.examplecapital.test/team"
    assert out[1].data["email_status"] == "not_available"  # single-token name cannot fill {last}


def test_pattern_shape_and_tokens_enforced(tmp_path):
    v = _ctx(tmp_path)
    bad = {"pattern": "{firstname}.{last}@examplecapital.test", "domain": "examplecapital.test",
           "evidence_example": "rahul.shah@examplecapital.test", "evidence_source_ids": ["S6"]}
    out = _people(v, [_person(email="x@examplecapital.test", email_status="estimated")], bad)
    assert out[0].data["email_status"] == "not_available"
    v = _ctx(tmp_path)
    mismatch = {"pattern": "{f}{last}@examplecapital.test", "domain": "examplecapital.test",
                "evidence_example": "rahul.shah@examplecapital.test", "evidence_source_ids": ["S6"]}
    out = _people(v, [_person(email="x@examplecapital.test", email_status="estimated")], mismatch)
    assert out[0].data["email_status"] == "not_available"
    assert apply_pattern("{f}.{l}_{last}@x.test", "Priya Mehta") == "p.m_mehta@x.test"


def test_phone_requires_official_site(tmp_path):
    v = _ctx(tmp_path)
    out = _people(v, [_person(phone="+91 22 4000 1234", phone_source_ids=["S6"]),
                      _person(full_name="Other Person", phone="+91 22 4000 1234", phone_source_ids=["S5"]),
                      _person(full_name="Third Person", phone="+91 99999 11111", phone_source_ids=["S6"])])
    assert out[0].data["phone"] == "+912240001234" and out[0].data["phone_status"] == "verified"
    assert out[1].data["phone"] is None  # LinkedIn result is not the company's own site
    assert out[2].data["phone"] is None  # not verbatim on the page


def test_low_relevance_and_limits(tmp_path):
    v = _ctx(tmp_path)
    people = [_person(full_name=f"Person {chr(65 + i)}", relevance_score=9 - i % 3) for i in range(8)]
    people.append(_person(full_name="Low One", relevance_score=3))
    people.append(_person(full_name="Submitted Low", relevance_score=2, is_submitted_person=True))
    out = _people(v, people)
    names = [p.data["full_name"] for p in out]
    assert "Low One" not in names and "Submitted Low" in names
    assert len(out) == v.settings.research_max_new_contacts + 1


def test_within_job_duplicates_merged(tmp_path):
    v = _ctx(tmp_path)
    out = _people(v, [_person(full_name="Priya Mehta", role_evidence_source_ids=["S5"], linkedin_source_id="S5"),
                      _person(full_name="Priya  Mehta", role_evidence_source_ids=["S7"])])
    assert len(out) == 1 and set(out[0].role_ids) == {"S5", "S7"}


def test_opportunity_status_rules(tmp_path):
    v = _ctx(tmp_path)
    past = validate_opportunity(OpportunityX(title="Summer Analyst", status="currently_open", deadline="2026-10-01",
                                             source_ids=["S4"], relevance_score=8), "examplecapital.test", None, v)
    assert past.data["status"] == "closed"
    li = validate_opportunity(OpportunityX(title="LinkedIn role", status="currently_open", source_ids=["S2"],
                                           relevance_score=8), "examplecapital.test", None, v)
    assert li.data["status"] == "unverified"
    bad_date = validate_opportunity(OpportunityX(title="Fuzzy", deadline="mid-January", source_ids=["S4"]),
                                    "examplecapital.test", None, v)
    assert bad_date.data["deadline"] is None and bad_date.data["deadline_text"] == "mid-January"
    assert validate_opportunity(OpportunityX(title="", source_ids=["S4"]), None, None, v) is None
    assert validate_opportunity(OpportunityX(title="No source", source_ids=["S99"]), None, None, v) is None
    excluded = validate_opportunity(OpportunityX(title="Sales intern", role_family="excluded", relevance_score=12,
                                                 source_ids=["S4"]), None, None, v)
    assert excluded.data["relevance_score"] == 4


def test_website_must_match_ledger_domain(tmp_path):
    v = _ctx(tmp_path)
    assert validate_website("https://www.examplecapital.test/about", v) == ("https://www.examplecapital.test",
                                                                           "examplecapital.test")
    assert validate_website("https://made-up-site.test", v) == (None, None)
    assert validate_website("https://www.linkedin.com/company/x", v) == (None, None)


def test_company_extraction_primary_without_sources_not_resolved(tmp_path):
    v = _ctx(tmp_path)
    ex = load_json("structure_company.json")
    ex["companies"][0].update({"fact_sources": [{"field": "official_name", "source_ids": ["S99"]}],
                               "website": "https://invented.test"})
    cv = validate_company_extraction(CompanyExtraction.model_validate(ex), v, discovery=False)
    assert cv.primary is None and not cv.resolved
