"""classify_rule table tests covering every row of RESEARCH_ENGINE.md §4.1."""

from __future__ import annotations

import pytest

from app.research.classifier import classify_rule, name_guess_from_slug, provisional


@pytest.mark.parametrize("text,expected", [
    ("https://www.linkedin.com/in/priya-mehta-3b1a92", "linkedin_profile_url"),            # U1
    ("linkedin.com/pub/rahul-shah/1/2/3", "linkedin_profile_url"),                         # U1 (no scheme)
    ("https://www.linkedin.com/jobs/view/m-a-analyst-intern-at-example-3912345678", "linkedin_job_url"),  # U2
    ("https://www.linkedin.com/jobs/search/?currentJobId=3912345678&keywords=m%26a", "linkedin_job_url"),  # U2
    ("https://www.linkedin.com/company/example-capital-advisors/", "linkedin_company_url"),  # U3
    ("https://www.linkedin.com/posts/someone_activity-123", "other_url"),                  # U4
    ("https://boards.greenhouse.io/examplecapital/jobs/4567890", "job_posting_url"),       # U5
    ("https://internshala.com/internship/detail/finance-internship-in-mumbai-at-x1234", "job_posting_url"),  # U5
    ("https://boards.greenhouse.io/examplecapital", "careers_page_url"),                   # U6
    ("https://www.examplecapital.test/careers/summer-analyst-2027-mumbai", "job_posting_url"),  # U7
    ("https://www.examplecapital.test/jobs/88231", "job_posting_url"),                    # U7
    ("https://careers.examplecapital.test/", "careers_page_url"),                         # U8
    ("https://www.examplecapital.test/early-careers", "careers_page_url"),                # U8
    ("https://www.examplecapital.test/", "company_website"),                              # U9
    ("examplecapital.test", "company_website"),                                           # U9 (no scheme)
    ("https://www.examplecapital.test/about-us", "company_website"),                      # U9
    ("https://www.examplecapital.test/insights/2026/deal-review", "other_url"),           # U10
])
def test_url_rules(text, expected):
    r = classify_rule(text)
    assert r.input_type == expected
    assert r.mode == "target"
    assert r.extracted["url"].startswith("https://")


def test_linkedin_extraction():
    r = classify_rule("https://www.linkedin.com/in/priya-mehta-3b1a92")
    assert r.extracted["linkedin_slug"] == "priya-mehta-3b1a92"
    assert r.extracted["name_guess"] == "Priya Mehta"
    r = classify_rule("https://www.linkedin.com/jobs/view/3912345678")
    assert r.extracted["linkedin_job_id"] == "3912345678"
    r = classify_rule("https://www.linkedin.com/company/example-capital-advisors")
    assert r.extracted["company_name"] == "Example Capital Advisors"
    r = classify_rule("https://boards.greenhouse.io/examplecapital")
    assert r.extracted["company_name"] == "Examplecapital"


@pytest.mark.parametrize("slug,guess", [
    ("priya-mehta-3b1a92", "Priya Mehta"), ("rahul-shah", "Rahul Shah"), ("anita-k-rao-a1b2c3d", "Anita K Rao"),
    ("madonna", ""), ("a-b-c-d-e", ""), ("john-smith-12345", "John Smith"),
])
def test_name_guess(slug, guess):
    assert name_guess_from_slug(slug) == guess


def test_text_rules():
    long_text = "boutique private equity funds in Bangalore that hire undergraduate interns for deal sourcing and analysis work"
    r = classify_rule(long_text)  # T1
    assert (r.input_type, r.mode) == ("free_text", "discovery")
    assert r.extracted["location_hint"] == "Bangalore"

    r = classify_rule("M&A Analyst Intern at Example Capital Advisors")  # T2 with company
    assert (r.input_type, r.mode) == ("role_title", "target")
    assert r.extracted["role_title"] == "M&A Analyst Intern"
    assert r.extracted["company_name"] == "Example Capital Advisors"

    r = classify_rule("Summer Analyst – Investment Banking, Mumbai")  # T2 discovery (domain qualifier, not a company)
    assert (r.input_type, r.mode) == ("role_title", "discovery")
    assert r.extracted["company_name"] == ""

    r = classify_rule("M&A Analyst Intern")  # T2 discovery
    assert (r.input_type, r.mode) == ("role_title", "discovery")

    r = classify_rule("Example Capital Advisors")  # T3
    assert r.input_type == "company_name" and r.extracted["company_name"] == "Example Capital Advisors"
    assert classify_rule("Mehta & Co").input_type == "company_name"  # T3 (& co)

    assert classify_rule("KPMG").input_type == "company_name"  # T4

    r = classify_rule("Priya Mehta")  # T5
    assert r.input_type is None and r.candidates == ["person_name", "company_name"]
    r = classify_rule("R. K. Sharma")
    assert r.input_type is None and r.candidates[0] == "person_name"

    r = classify_rule("global markets desk mumbai")  # T6
    assert r.input_type is None and r.candidates == ["company_name", "free_text"]


def test_provisional_classification():
    t, c, mode = provisional(classify_rule("Priya Mehta"))
    assert t == "person_name" and c["confidence"] == "low" and mode == "target"
    t, c, mode = provisional(classify_rule("Investment banking internships in Mumbai"))
    assert t == "role_title" and mode == "discovery" and c["location_hint"] == "Mumbai"
