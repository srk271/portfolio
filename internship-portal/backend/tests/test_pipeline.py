"""End-to-end pipeline runs with the mocked Claude gateway."""

from __future__ import annotations

import anthropic
from sqlalchemy import select

from app.models import (
    ActivityLog,
    Company,
    Contact,
    FieldChange,
    Opportunity,
    RecordSource,
    ResearchJob,
    ResearchJobEvent,
    ResearchJobResult,
    ResearchQueueItem,
)
from app.research.errors import ModelRefusal
from app.research.prompts import RESEARCH_COMPANY_SYSTEM
from tests.conftest import run_with, submit_job
from tests.fakes import FakeGateway, full_pipeline_gateway, load_json, message, structured_message


def test_full_pipeline_end_to_end(session_factory, settings):
    job_id = submit_job(session_factory, "Example Capital Advisors")
    gw = full_pipeline_gateway()
    assert run_with(session_factory, settings, job_id, gw) == "succeeded"

    with session_factory() as s:
        job = s.get(ResearchJob, job_id)
        assert job.status == "succeeded" and job.progress_percent == 100 and job.current_step == "finalize"
        assert job.finished_at is not None and job.current_message == "Done"
        assert job.summary.startswith("Example Capital Advisors is a Mumbai M&A boutique")
        assert "Found three relevant people" in job.summary
        assert job.report_company and "COMPANY RESEARCH REPORT" in job.report_company
        assert job.report_people and "PEOPLE RESEARCH REPORT" in job.report_people
        assert job.web_search_requests == 3 and job.web_fetch_requests == 2
        assert job.input_tokens > 0 and job.estimated_cost_usd is not None and float(job.estimated_cost_usd) > 0
        assert job.model == "claude-sonnet-5-5"
        assert {e["id"] for e in job.ledger} >= {"S1", "S4", "S5", "S6"}
        assert all("text" not in e for e in job.ledger)  # page text is never persisted
        assert "Confirm Anita Rao's email address" in job.pending_tasks
        # research history: results rows for every entity the job touched
        results = s.scalars(select(ResearchJobResult).where(ResearchJobResult.job_id == job_id)).all()
        types = sorted(str(r.entity_type) for r in results)
        assert types.count("company") == 2  # primary + similar light company
        assert types.count("contact") == 3
        assert types.count("opportunity") == 2
        assert (job.companies_found, job.contacts_found, job.opportunities_found) == (2, 3, 2)
        events = s.scalars(select(ResearchJobEvent).where(ResearchJobEvent.job_id == job_id)).all()
        msgs = [e.message for e in events]
        assert any(m.startswith('Searched: "Example Capital Advisors careers') for m in msgs)
        assert any(m.startswith("Fetched: https://www.examplecapital.test/careers") for m in msgs)
        assert any("Search failed: too_many_requests" in m for m in msgs)

        company = s.scalars(select(Company).where(Company.domain == "examplecapital.test")).one()
        assert company.name == "Example Capital Advisors Pvt. Ltd."
        assert company.normalized_name == "example capital advisors"
        assert company.website == "https://www.examplecapital.test"
        assert company.india_presence == "india_office"
        assert company.research_depth == "full"
        assert company.linkedin_url == "https://www.linkedin.com/company/example-capital-advisors"
        assert company.priority_score == 10  # D9 I10 A10 C10 -> 9.6 -> 10
        assert company.outreach_strategy.startswith("Start with Priya Mehta")
        assert company.first_researched_at is not None and company.last_researched_at is not None

        opps = {o.title: o for o in s.scalars(select(Opportunity)).all()}
        assert set(opps) == {"Summer Analyst Programme 2027 – M&A", "Marketing Intern"}
        summer = opps["Summer Analyst Programme 2027 – M&A"]
        assert summer.status == "currently_open" and summer.shortlisted and summer.relevance_score == 9
        assert summer.deadline.isoformat() == "2027-01-15"
        # application URL was not retrieved itself -> falls back to the careers page source (V3)
        assert summer.application_url == "https://www.examplecapital.test/careers"
        assert summer.application_url_key is None
        marketing = opps["Marketing Intern"]
        assert marketing.relevance_score == 4 and marketing.shortlisted is False  # excluded role capped at 4
        assert marketing.stipend is None  # placeholder "Not found" -> NULL

        contacts = {c.full_name: c for c in s.scalars(select(Contact)).all()}
        assert set(contacts) == {"Rahul Shah", "Priya Mehta", "Anita Rao"}
        rahul, priya, anita = contacts["Rahul Shah"], contacts["Priya Mehta"], contacts["Anita Rao"]
        assert rahul.email_status == "verified" and rahul.professional_email == "rahul.shah@examplecapital.test"
        assert rahul.email_source_url == "https://www.examplecapital.test/team"
        assert rahul.phone == "+912240001234" and rahul.phone_status == "verified"
        assert rahul.seniority == "vp"
        assert priya.email_status == "estimated"
        assert priya.professional_email == "priya.mehta@examplecapital.test"  # recomputed, not the model's guess
        assert priya.email_pattern == "{first}.{last}@examplecapital.test"
        assert priya.email_source_url == "https://www.examplecapital.test/team"
        assert priya.linkedin_url == "https://www.linkedin.com/in/priya-mehta-3b1a92"
        assert priya.linkedin_slug == "priya-mehta-3b1a92"
        assert priya.relevance_score == 9
        assert anita.professional_email == "anita.rao@examplecapital.test" and anita.email_status == "estimated"
        assert anita.phone is None and anita.other_contacts == []
        assert [c.full_name for c in sorted(contacts.values(), key=lambda c: c.recommended_rank)] == [
            "Priya Mehta", "Rahul Shah", "Anita Rao"]
        assert all(c.outreach_priority == "high" for c in contacts.values())
        for c in contacts.values():
            assert c.source_url and c.last_verified_at is not None

        pattern_src = s.scalars(select(RecordSource).where(RecordSource.entity_id == priya.id,
                                                          RecordSource.entity_type == "contact",
                                                          RecordSource.field == "email_pattern")).one()
        assert pattern_src.url == "https://examplecapital.test/team" and pattern_src.source_type == "official_site"
        assert "rahul.shah@examplecapital.test" in pattern_src.snippet

        similar = s.scalars(select(Company).where(Company.domain == "similarco.test")).one()
        assert similar.research_depth == "light" and similar.discovered_from_company_id == company.id
        assert similar.priority_score is None
        assert s.scalars(select(Company).where(Company.name == "Ghost Advisors")).first() is None
        item = s.scalars(select(ResearchQueueItem)).one()
        assert item.company_id == similar.id and item.status == "pending"
        assert item.input_text == "https://www.similarco.test"
        kinds = {str(a.kind) for a in s.scalars(select(ActivityLog)).all()}
        assert {"job_submitted", "job_started", "job_finished", "queue_item_added"} <= kinds
        created_rows = s.scalars(select(FieldChange).where(FieldChange.field == "*")).all()
        assert len(created_rows) >= 6

        warnings = " | ".join(job.warnings)
        assert "Dropped opportunity 'Equity Research Intern'" in warnings
        assert "Dropped Ghost Person" in warnings
        assert "Dropped email for Anita Rao" in warnings
        assert "Dropped Low Relevance" in warnings
        assert "Dropped similar company 'Ghost Advisors'" in warnings

    # Gateway usage: frozen tools across the pause_turn continuation, content appended unchanged.
    a1, a2, b1 = gw.research_calls
    assert a1["tools"] == a2["tools"] and a1["system_hash"] == a2["system_hash"]
    assert a1["n_messages"] == 1 and a2["n_messages"] == 2
    assert a2["messages"][1]["role"] == "assistant"
    assert [t["name"] for t in a1["tools"]] == ["web_search", "web_fetch"]
    assert a1["tools"][0]["type"] == "web_search_20260209" and a1["tools"][1]["type"] == "web_fetch_20260209"
    assert "linkedin.com" in a1["tools"][1]["blocked_domains"]
    assert a1["tools"][0]["max_uses"] == 12 and a1["tools"][1]["max_uses"] == 9
    assert b1["tools"][0]["max_uses"] == 18 and b1["tools"][1]["max_uses"] == 14
    assert "https://www.examplecapital.test/team" not in a1["messages"][0]["content"]
    assert "https://www.examplecapital.test" in b1["messages"][0]["content"]
    struct_company = gw.structured_calls[0]["user"]
    assert "⟦NOT IN LEDGER⟧" in struct_company and "[S4] kind=fetched" in struct_company


def test_rerun_merges_without_blanking(session_factory, settings):
    job1 = submit_job(session_factory, "Example Capital Advisors")
    assert run_with(session_factory, settings, job1, full_pipeline_gateway()) == "succeeded"
    with session_factory() as s:
        company = s.scalars(select(Company).where(Company.domain == "examplecapital.test")).one()
        company_id = company.id
    # Second run: structuring returns empty values for most fields; existing data must survive.
    sparse = load_json("structure_company.json")
    c = sparse["companies"][0]
    c.update({"industry": "", "headquarters": "Not found", "office_locations": [], "india_presence": "unknown",
              "description": "", "hiring_status": "unknown", "domain_fit_score": 8,
              "relevance_departments": None})
    c["opportunities"][0]["status"] = "unverified"
    gw = FakeGateway(
        research=[message("company_stage_a_1.json"), message("company_stage_a_2.json"), message("people_stage_b.json")],
        structured=[structured_message(sparse), structured_message(load_json("structure_people.json"))])
    from app.models.enums import JobOrigin
    job2 = submit_job(session_factory, "https://www.examplecapital.test", origin=JobOrigin.rerun,
                      target_company_id=company_id)
    assert run_with(session_factory, settings, job2, gw) == "succeeded"
    with session_factory() as s:
        company = s.get(Company, company_id)
        assert company.industry == "Investment Banking & Advisory"
        assert company.headquarters == "Mumbai, India"
        assert company.india_presence == "india_office"
        assert company.hiring_status == "actively_hiring_interns"
        assert company.domain_fit_score == 8
        summer = s.scalars(select(Opportunity).where(Opportunity.title.like("Summer%"))).one()
        assert summer.status == "currently_open"  # weak 'unverified' never replaces a confirmed status
        assert s.scalar(select(Company.id).where(Company.domain == "examplecapital.test")) == company_id
        assert len(s.scalars(select(Contact)).all()) == 3  # contacts deduped, not duplicated
        fit_change = s.scalars(select(FieldChange).where(FieldChange.entity_id == company_id,
                                                        FieldChange.field == "domain_fit_score")).one()
        assert (fit_change.old_value, fit_change.new_value, fit_change.change_source) == (9, 8, "research")
        results = s.scalars(select(ResearchJobResult).where(ResearchJobResult.job_id == job2,
                                                            ResearchJobResult.entity_id == company_id,
                                                            ResearchJobResult.entity_type == "company")).one()
        assert results.action == "updated"
        assert "already in the database" in gw.research_calls[0]["messages"][0]["content"]


def test_target_not_identified_fails(session_factory, settings):
    job_id = submit_job(session_factory, "Mehta & Co")
    ambiguous = {"target_resolution": {"status": "ambiguous", "note": "Two firms match.", "candidates": [
        {"name": "Mehta & Co Chartered Accountants", "description": "CA firm in Pune", "source_ids": ["S1"]},
        {"name": "Mehta & Co Advisors", "description": "Advisory in Delhi", "source_ids": ["S2"]}]},
        "companies": [], "submitted_person": {}, "similar_companies": [], "research_summary": "",
        "pending_tasks": []}
    gw = FakeGateway(research=[message("company_stage_a_2.json")], structured=[structured_message(ambiguous)])
    assert run_with(session_factory, settings, job_id, gw) == "failed"
    with session_factory() as s:
        job = s.get(ResearchJob, job_id)
        assert job.error_code == "target_not_identified"
        assert "Mehta & Co Chartered Accountants" in job.summary
        assert job.pending_tasks and s.scalars(select(Company)).first() is None


def test_stage_b_failure_gives_partial(session_factory, settings):
    job_id = submit_job(session_factory, "Example Capital Advisors")
    gw = FakeGateway(
        research=[message("company_stage_a_1.json"), message("company_stage_a_2.json"),
                  message("people_stage_b.json", stop_reason="refusal",
                          stop_details={"type": "refusal", "category": "cyber", "explanation": "declined"})],
        structured=[structured_message(load_json("structure_company.json"))])
    assert run_with(session_factory, settings, job_id, gw) == "partial"
    with session_factory() as s:
        job = s.get(ResearchJob, job_id)
        assert job.error_code == "model_refusal"
        company = s.scalars(select(Company).where(Company.domain == "examplecapital.test")).one()
        assert company.research_depth == "light"  # people stage did not complete
        assert any("Re-run research to find contacts" in t for t in job.pending_tasks)
        assert s.scalars(select(Opportunity)).first() is not None


def test_stage_a_refusal_fails(session_factory, settings):
    job_id = submit_job(session_factory, "Example Capital Advisors")
    refusal = message("company_stage_a_2.json", stop_reason="refusal",
                      stop_details={"type": "refusal", "category": "cyber", "explanation": "declined"})
    assert run_with(session_factory, settings, job_id, FakeGateway(research=[refusal])) == "failed"
    with session_factory() as s:
        assert s.get(ResearchJob, job_id).error_code == "model_refusal"


def test_structuring_retry_then_output_invalid(session_factory, settings):
    job_id = submit_job(session_factory, "Example Capital Advisors")
    gw = FakeGateway(research=[message("company_stage_a_2.json")],
                     structured=[structured_message("{not json"), structured_message("", stop_reason="max_tokens")])
    assert run_with(session_factory, settings, job_id, gw) == "failed"
    assert [c["max_tokens"] for c in gw.structured_calls] == [16000, 32000]
    with session_factory() as s:
        assert s.get(ResearchJob, job_id).error_code == "output_invalid"


def test_empty_report_fails_no_report(session_factory, settings):
    job_id = submit_job(session_factory, "Example Capital Advisors")
    empty = load_json("company_stage_a_1.json")
    empty["stop_reason"] = "end_turn"
    assert run_with(session_factory, settings, job_id, FakeGateway(research=[message(empty)])) == "failed"
    with session_factory() as s:
        assert s.get(ResearchJob, job_id).error_code == "no_report"


def test_auth_error_maps_to_code(session_factory, settings):
    import httpx

    job_id = submit_job(session_factory, "Example Capital Advisors")
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    err = anthropic.AuthenticationError("invalid x-api-key", response=httpx.Response(401, request=req), body=None)
    assert run_with(session_factory, settings, job_id, FakeGateway(research=[err])) == "failed"
    with session_factory() as s:
        job = s.get(ResearchJob, job_id)
        assert job.error_code == "anthropic_auth_failed" and "ANTHROPIC_API_KEY" in job.error_message


def test_server_error_retried_once(session_factory, settings):
    import httpx

    job_id = submit_job(session_factory, "Example Capital Advisors")
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    err = anthropic.InternalServerError("overloaded", response=httpx.Response(529, request=req), body=None)
    gw = full_pipeline_gateway()
    gw.research_queue.insert(0, err)
    assert run_with(session_factory, settings, job_id, gw) == "succeeded"
    assert len(gw.research_calls) == 4


def test_missing_api_key_fails_job(tmp_path, session_factory):
    from tests.conftest import make_settings

    no_key = make_settings(tmp_path)
    job_id = submit_job(session_factory, "Example Capital Advisors")
    gw = FakeGateway()
    assert run_with(session_factory, no_key, job_id, gw) == "failed"
    assert gw.research_calls == [] and gw.structured_calls == []
    with session_factory() as s:
        assert s.get(ResearchJob, job_id).error_code == "anthropic_not_configured"


def test_cancel_between_steps(session_factory, settings):
    job_id = submit_job(session_factory, "Example Capital Advisors")

    class CancellingGateway(FakeGateway):
        def research(self, **kw):
            resp = super().research(**kw)
            with session_factory() as s:
                s.get(ResearchJob, job_id).cancel_requested = True
                s.commit()
            return resp

    gw = CancellingGateway(research=[message("company_stage_a_2.json")],
                           structured=[structured_message(load_json("structure_company.json"))])
    assert run_with(session_factory, settings, job_id, gw) == "cancelled"
    with session_factory() as s:
        job = s.get(ResearchJob, job_id)
        assert job.status == "cancelled" and job.finished_at is not None
    assert gw.structured_calls == []


def test_llm_classification_for_ambiguous_input(session_factory, settings):
    from app.research.context import JobContext
    from app.research.pipeline import Pipeline

    job_id = submit_job(session_factory, "Priya Mehta")
    with session_factory() as s:
        assert s.get(ResearchJob, job_id).input_type == "person_name"  # provisional first candidate
    gw = FakeGateway(structured=[structured_message(load_json("classify_person.json"), model="claude-haiku-5-5")])
    p = Pipeline(JobContext(job_id, gateway=gw, settings=settings, session_factory=session_factory))
    p._load()
    p.step_classify()
    assert gw.structured_calls[0]["model"] == "claude-haiku-5-5"
    assert gw.structured_calls[0]["user"] == "Input line: <<<Priya Mehta>>>"
    with session_factory() as s:
        job = s.get(ResearchJob, job_id)
        assert job.classification_method == "llm" and job.input_type == "person_name"
        assert job.classification["person_name"] == "Priya Mehta" and job.mode == "target"


def test_llm_classification_failure_keeps_rule_result(session_factory, settings):
    from app.research.context import JobContext
    from app.research.pipeline import Pipeline

    job_id = submit_job(session_factory, "Blue Ridge Partners Group India")
    job_id2 = submit_job(session_factory, "global markets desk mumbai team")
    gw = FakeGateway(structured=[ValueError("boom")])
    p = Pipeline(JobContext(job_id2, gateway=gw, settings=settings, session_factory=session_factory))
    p._load()
    p.step_classify()
    assert any("AI classification unavailable; treated as Company name" in w for w in p.ctx.warnings)
    with session_factory() as s:
        assert s.get(ResearchJob, job_id2).classification_method == "rule"
        assert s.get(ResearchJob, job_id).input_type == "company_name"


def test_discovery_mode_queues_secondaries(session_factory, settings):
    job_id = submit_job(session_factory, "M&A analyst internships in Mumbai")
    with session_factory() as s:
        job = s.get(ResearchJob, job_id)
        assert job.mode == "discovery" and job.input_type == "role_title"
    ext = load_json("structure_company.json")
    second = dict(ext["companies"][0], is_primary=False, official_name="Similar Co Partners",
                  website="https://www.similarco.test", linkedin_company_source_id="",
                  fact_sources=[{"field": "official_name", "source_ids": ["S3"]}], opportunities=[])
    ext["companies"].append(second)
    ext["similar_companies"] = []
    gw = FakeGateway(
        research=[message("company_stage_a_1.json"), message("company_stage_a_2.json"), message("people_stage_b.json")],
        structured=[structured_message(ext), structured_message(load_json("structure_people.json"))])
    assert run_with(session_factory, settings, job_id, gw) == "succeeded"
    assert gw.research_calls[0]["tools"][0]["max_uses"] == 15  # 0.75 of 20 in discovery mode
    assert RESEARCH_COMPANY_SYSTEM  # the verbatim prompt is used
    with session_factory() as s:
        sec = s.scalars(select(Company).where(Company.domain == "similarco.test")).one()
        assert sec.research_depth == "light" and sec.priority_score is not None  # light formula with domain fit
        item = s.scalars(select(ResearchQueueItem).where(ResearchQueueItem.company_id == sec.id)).one()
        assert item.reason.startswith("Found in role discovery for")
        primary = s.scalars(select(Company).where(Company.domain == "examplecapital.test")).one()
        assert primary.research_depth == "full"


def test_model_refusal_exception_message():
    err = ModelRefusal(type("SD", (), {"category": "cyber", "explanation": "no"})())
    assert "cyber" in err.message
