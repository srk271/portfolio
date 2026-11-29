"""Ledger ingest, annotation and rendering (RESEARCH_ENGINE.md §6)."""

from __future__ import annotations

from app.research.ledger import SourceLedger, collect_text
from tests.fakes import message


def _ledger():
    led = SourceLedger()
    stats = led.ingest([message("company_stage_a_1.json"), message("company_stage_a_2.json")], "research_company")
    return led, stats


def test_ingest_results_fetch_citations_and_errors():
    led, stats = _ledger()
    assert [e.id for e in led.entries] == ["S1", "S2", "S3", "S4"]
    s1 = led.get("S1")
    assert s1.kinds == {"search_result", "cited"} and s1.page_age == "October 2, 2026"
    assert s1.snippets == ["Example Capital Advisors is a Mumbai-based mid-market M&A advisory boutique."]
    s4 = led.get("S4")
    assert s4.kinds == {"fetched"} and "Applications close on 15 January 2027" in s4.text
    assert s4.title == "Careers | Example Capital Advisors"
    assert s4.retrieved_at.isoformat().startswith("2026-11-28T09:00")
    assert "careers@examplecapital.test" in led.evidence("S4")
    # nested call with `caller` (dynamic filtering) whose content is an error object, not a list
    assert stats.searches == 2 and stats.search_errors == 1 and stats.fetches == 1
    assert stats.error_codes == ["Search failed: too_many_requests"]
    assert led.by_url("https://examplecapital.test/careers").id == "S4"


def test_same_url_keeps_one_id_across_stages():
    led, _ = _ledger()
    led.ingest([message("company_stage_a_1.json")], "research_people")
    assert len(led.entries) == 4
    assert led.get("S1").stages == {"research_company", "research_people"}


def test_annotation_marks_unretrieved_urls():
    led, _ = _ledger()
    text = led.annotate([message("company_stage_a_1.json"), message("company_stage_a_2.json")], "research_company")
    assert "boutique. ⟦S1⟧" in text
    assert "https://www.examplecapital.test/careers ⟦S4⟧" in text
    assert "https://news.unretrieved.test/story ⟦NOT IN LEDGER⟧." in text


def test_render_priority_and_persisted():
    led, _ = _ledger()
    led.add_user_input("https://www.linkedin.com/in/priya-mehta-3b1a92", "research_company")
    out = led.render("research_company", "no urls here")
    assert "[S1] kind=cited,search_result" in out
    assert "[S4] kind=fetched" in out and "excerpt:" in out and 'line: "Write to careers@examplecapital.test' in out
    assert "[S5] kind=user_input" in out
    assert "[S2] kind=search_result | https://www.linkedin.com/company/" in out  # linkedin.com search result
    assert "[S3]" not in out  # plain search result, not cited/fetched/referenced -> not rendered
    out2 = led.render("research_company", "see https://www.similarco.test/")
    assert "[S3]" in out2  # referenced by URL in the report
    persisted = led.persisted("examplecapital.test")
    by_id = {e["id"]: e for e in persisted}
    assert by_id["S4"]["source_type"] == "careers_page" and "text" not in by_id["S4"]
    assert by_id["S5"]["source_type"] == "user_input"
    assert by_id["S1"]["retrieved_at"].endswith("Z")


def test_broker_domains_ignored():
    led = SourceLedger()
    led.ingest([message({**message("company_stage_a_1.json").model_dump(), "content": [
        {"type": "web_search_tool_result", "tool_use_id": "x", "content": [
            {"type": "web_search_result", "url": "https://rocketreach.co/person", "title": "x", "encrypted_content": "e"}]}
    ]})], "research_company")
    assert led.entries == []


def test_collect_text_joins_text_blocks():
    text = collect_text([message("company_stage_a_1.json"), message("company_stage_a_2.json")])
    assert text.startswith("# COMPANY RESEARCH REPORT")
    assert "mid-market M&A advisory boutique.\n- Careers page" in text
