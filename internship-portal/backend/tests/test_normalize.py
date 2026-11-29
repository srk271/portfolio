from __future__ import annotations

import pytest

from app.services.normalize import (
    clean_text,
    is_posting_specific,
    linkedin_profile_slug,
    normalize_company_name,
    normalize_input_text,
    normalize_person_name,
    normalize_title,
    normalize_url,
    registrable_domain,
)


@pytest.mark.parametrize("name,expected", [
    ("Example Capital Advisors Pvt. Ltd.", "example capital advisors"),
    ("The Example Group Private Limited", "example group"),
    ("Exámple & Partners LLP", "example and partners"),
    ("Example Capital India Ltd", "example capital india"),
    ("Mehta & Co.", "mehta"),
    ("Company", "company"),
])
def test_company_name(name, expected):
    assert normalize_company_name(name) == expected


def test_person_and_title():
    assert normalize_person_name("Dr. Priya Mehta, CFA") == "priya mehta"
    assert normalize_person_name("CA Rahul Shah MBA") == "rahul shah"
    assert normalize_title("Summer Internship 2027 – M&A Analyst") == "summer intern m and a analyst"
    assert normalize_title("Winter Interns") == "winter intern"


def test_domains_offline():
    assert registrable_domain("https://careers.examplecapital.co.in/jobs") == "examplecapital.co.in"
    assert registrable_domain("www.examplecapital.test") == "examplecapital.test"
    assert registrable_domain("https://boards.greenhouse.io/x") is None  # job board / ATS
    assert registrable_domain("https://in.linkedin.com/in/x") is None


def test_normalize_url():
    assert normalize_url("HTTPS://WWW.Example.com:443/Path/?utm_source=x&b=2&a=1#frag") == "https://example.com/Path?a=1&b=2"
    assert normalize_url("https://example.com") == "https://example.com/"
    assert normalize_url("mailto:a@b.com") is None and normalize_url("javascript:alert(1)") is None
    assert normalize_url("https://in.linkedin.com/in/Priya-Mehta-3B1A92?trk=x") == "https://linkedin.com/in/priya-mehta-3b1a92"
    assert normalize_url("https://www.linkedin.com/jobs/view/m-a-intern-3912345678/") == "https://linkedin.com/jobs/view/3912345678"
    assert normalize_url("https://www.linkedin.com/jobs/search?currentJobId=3912345678") == "https://linkedin.com/jobs/view/3912345678"
    assert linkedin_profile_slug("linkedin.com/in/priya-mehta") == "priya-mehta"
    assert normalize_input_text("  Example   Capital ") == "example capital"
    assert normalize_input_text("www.Example.com/") == "https://example.com/"


def test_posting_specific():
    careers = "https://www.examplecapital.test/careers"
    assert not is_posting_specific(careers, careers)
    assert not is_posting_specific("https://www.examplecapital.test/", careers)
    assert not is_posting_specific("https://www.examplecapital.test/internships", careers)
    assert is_posting_specific("https://www.examplecapital.test/careers/summer-analyst-2027-mumbai", careers)
    assert is_posting_specific("https://jobs.lever.co/examplecapital/abc", careers)


def test_placeholders():
    for v in ("Not found", "N/A", " unknown ", "-", "—", "Not specified", ""):
        assert clean_text(v) is None
    assert clean_text(" Mumbai ") == "Mumbai"
