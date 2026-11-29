"""Dedupe rules (DATABASE.md §4.4) and merge rules (§5)."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select

from app.db import utcnow
from app.models import Company, Contact, FieldChange, Opportunity
from app.models.enums import EntityType
from app.services.dedupe import dedupe_within, match_company, match_contact, match_opportunity
from app.services.merge import merge_entity, union_lists


def _company(db, name, domain=None, **kw):
    from app.services.normalize import normalize_company_name

    c = Company(name=name, normalized_name=normalize_company_name(name), domain=domain, **kw)
    db.add(c)
    db.flush()
    return c


def _contact(db, company, name, slug=None, **kw):
    from app.services.normalize import normalize_person_name

    c = Contact(company_id=company.id, full_name=name, normalized_name=normalize_person_name(name),
                linkedin_slug=slug, source_url="https://x.test/team", **kw)
    db.add(c)
    db.flush()
    return c


def _opp(db, company, title, key=None, **kw):
    from app.services.normalize import normalize_title

    o = Opportunity(company_id=company.id, title=title, normalized_title=normalize_title(title), domain="m_and_a",
                    application_url_key=key, source_url="https://x.test/careers", **kw)
    db.add(o)
    db.flush()
    return o


def test_company_match_rules(db):
    a = _company(db, "Example Capital Advisors Pvt Ltd", "examplecapital.test")
    b = _company(db, "Example Capital", None)
    assert match_company(db, target_company_id=b.id, domain="examplecapital.test", normalized_name="x") is b
    assert match_company(db, target_company_id=None, domain="examplecapital.test", normalized_name="zzz") is a
    # same normalized name, one side without domain -> match
    assert match_company(db, target_company_id=None, domain="other.test", normalized_name="example capital") is b
    assert match_company(db, target_company_id=None, domain=None, normalized_name="example capital advisors") is a
    # same name, different non-null domain -> different company (rule 4)
    c = _company(db, "Example Capital Advisors", "examplecapital-uk.test")
    assert match_company(db, target_company_id=None, domain="third.test",
                         normalized_name="example capital advisors") is None
    assert c.id != a.id


def test_contact_match_rules(db):
    co1, co2 = _company(db, "One", "one.test"), _company(db, "Two", "two.test")
    p = _contact(db, co1, "Priya Mehta", "priya-mehta-1")
    q = _contact(db, co1, "Rahul Shah")
    # another company: the slug only matches when the name matches too (the person moved jobs)
    assert match_contact(db, company_id=co2.id, slug="priya-mehta-1", normalized_name="priya mehta") is p
    assert match_contact(db, company_id=co2.id, slug="priya-mehta-1", normalized_name="x") is None
    assert match_contact(db, company_id=co1.id, slug=None, normalized_name="rahul shah") is q
    assert match_contact(db, company_id=co1.id, slug="rahul-shah-9", normalized_name="rahul shah") is q
    # same name, different slugs -> separate people
    assert match_contact(db, company_id=co1.id, slug="priya-mehta-2", normalized_name="priya mehta") is None


def test_opportunity_match_rules(db):
    co = _company(db, "One", "one.test")
    o = _opp(db, co, "Summer Internship 2027 - M&A Analyst", key="https://one.test/jobs/1234")
    assert match_opportunity(db, company_id=co.id, url_key="https://one.test/jobs/1234", normalized_title="x") is o
    assert match_opportunity(db, company_id=co.id, url_key=None, normalized_title="summer intern m and a analyst") is o
    assert match_opportunity(db, company_id=co.id, url_key="https://one.test/jobs/9999",
                             normalized_title="summer intern m and a analyst") is None


def test_merge_never_blanks_and_records_history(db):
    co = _company(db, "Example", "ex.test", industry="Advisory", headquarters="Mumbai, India",
                  office_locations=["Mumbai"], hiring_status="actively_hiring_interns")
    changed = merge_entity(db, EntityType.company, co, {
        "industry": "", "headquarters": None, "office_locations": [], "hiring_status": "unknown",
        "description": "New description.", "office_locations_x": None if False else None,
    } | {"office_locations": ["mumbai ", "Bengaluru"]}, job_id=None)
    assert changed
    assert co.industry == "Advisory" and co.headquarters == "Mumbai, India"
    assert co.hiring_status == "actively_hiring_interns"
    assert co.office_locations == ["Mumbai", "Bengaluru"]  # ordered union, case-insensitive dedupe
    rows = {r.field: r for r in db.scalars(select(FieldChange).where(FieldChange.entity_id == co.id))}
    assert set(rows) == {"description", "office_locations"}
    assert rows["description"].old_value is None and rows["description"].change_source == "research"
    assert rows["office_locations"].old_value == ["Mumbai"]


def test_locked_and_user_owned_fields_untouched(db):
    co = _company(db, "Example", "ex.test", industry="Mine", notes="private", locked_fields=["industry"])
    merge_entity(db, EntityType.company, co, {"industry": "Theirs", "notes": "overwrite"}, None)
    assert co.industry == "Mine" and co.notes == "private"
    ct = _contact(db, co, "Priya Mehta", outreach_status="contacted", next_follow_up_on=date.today())
    merge_entity(db, EntityType.contact, ct, {"outreach_status": "not_contacted", "next_follow_up_on": None}, None)
    assert ct.outreach_status == "contacted" and ct.next_follow_up_on is not None


def test_email_rank_rules(db):
    co = _company(db, "Example", "ex.test")
    ct = _contact(db, co, "Priya Mehta", professional_email="priya@ex.test", email_status="verified",
                  email_source_url="https://ex.test/team")
    warnings: list[str] = []
    merge_entity(db, EntityType.contact, ct, {"professional_email": "p.mehta@ex.test", "email_status": "estimated",
                                              "email_pattern": "{f}.{last}@ex.test",
                                              "email_source_url": "https://ex.test/x"}, None, warnings)
    assert ct.professional_email == "priya@ex.test" and ct.email_status == "verified"  # weaker never overwrites
    merge_entity(db, EntityType.contact, ct, {"professional_email": "other@ex.test", "email_status": "verified",
                                              "email_source_url": "https://ex.test/y"}, None, warnings)
    assert ct.professional_email == "priya@ex.test"
    assert warnings == ["Conflicting email for Priya Mehta; kept existing"]
    ct2 = _contact(db, co, "Rahul Shah", professional_email="rahul.shah@ex.test", email_status="estimated",
                   email_pattern="{first}.{last}@ex.test", email_source_url="https://ex.test/team")
    merge_entity(db, EntityType.contact, ct2, {"professional_email": "rshah@ex.test", "email_status": "public_unverified",
                                               "email_source_url": "https://news.test/a"}, None)
    assert (ct2.professional_email, ct2.email_status, ct2.email_pattern) == ("rshah@ex.test", "public_unverified", None)


def test_opportunity_status_and_last_checked(db):
    co = _company(db, "Example", "ex.test")
    old = utcnow() - timedelta(days=40)
    o = _opp(db, co, "Analyst Intern", status="currently_open", last_checked_at=old)
    merge_entity(db, EntityType.opportunity, o, {"status": "unverified"}, None)
    assert o.status == "currently_open" and o.last_checked_at == old
    merge_entity(db, EntityType.opportunity, o, {"status": "closed"}, None)
    assert o.status == "closed" and o.last_checked_at > old


def test_research_depth_never_downgraded(db):
    co = _company(db, "Example", "ex.test", research_depth="full")
    merge_entity(db, EntityType.company, co, {"research_depth": "light"}, None)
    assert co.research_depth == "full"


def test_union_lists_news_cap():
    news = [{"title": f"N{i}", "date": f"2026-0{i}-01", "url": f"https://n.test/{i}"} for i in range(1, 7)]
    merged, grew = union_lists(news[:3], news[3:], "recent_announcements")
    assert grew and len(merged) == 5 and merged[0]["title"] == "N6"


def test_dedupe_within():
    items = [{"k": "a", "n": 1}, {"k": "b", "n": 5}, {"k": "a", "n": 3}]
    out = dedupe_within(items, lambda i: [i["k"]], lambda i: i["n"], lambda keep, other: keep)
    assert [i["n"] for i in out] == [3, 5]
