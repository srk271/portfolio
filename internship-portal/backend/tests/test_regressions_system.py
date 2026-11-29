"""Regression tests for verified review findings outside pure validation (findings #1 dedupe, #5-#13)."""

from __future__ import annotations

import time
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.db import session_scope, utcnow
from app.main import create_app
from app.models import Company, Contact, FieldChange, Opportunity, ResearchJob
from app.models.enums import EntityType, JobOrigin
from app.research.context import JobContext
from app.research.pipeline import Pipeline
from app.research.tools import build_web_tools
from app.services import jobs as job_service
from app.services.dedupe import match_contact
from app.services.merge import merge_entity
from app.services.normalize import normalize_company_name, normalize_person_name, normalize_title
from app.worker import ResearchWorker, claim_next_job
from tests.conftest import make_settings, run_with, submit_job
from tests.fakes import FakeGateway, full_pipeline_gateway, load_json, message, structured_message


def _company(s, name, domain=None, **kw) -> Company:
    c = Company(name=name, normalized_name=normalize_company_name(name), domain=domain, **kw)
    s.add(c)
    s.flush()
    return c


def _contact(s, company, name, slug=None, **kw) -> Contact:
    c = Contact(company_id=company.id, full_name=name, normalized_name=normalize_person_name(name),
                linkedin_slug=slug, source_url="https://other.test/team", **kw)
    s.add(c)
    s.flush()
    return c


# --- #1 dedupe: a LinkedIn slug must not silently re-home another company's contact ----------------------------

def test_slug_match_across_companies_requires_name_match(db):
    co1, co2 = _company(db, "One", "one.test"), _company(db, "Two", "two.test")
    p = _contact(db, co1, "Priya Mehta", "priya-mehta-1")
    assert match_contact(db, company_id=co2.id, slug="priya-mehta-1", normalized_name="rahul shah") is None
    assert match_contact(db, company_id=co2.id, slug="priya-mehta-1", normalized_name="priya mehta") is p
    assert match_contact(db, company_id=co1.id, slug="priya-mehta-1", normalized_name="p mehta") is p  # same company


def test_pipeline_does_not_move_other_companys_contact_on_slug_clash(session_factory, settings):
    with session_scope(session_factory) as s:
        other = _company(s, "Other Co", "other.test")
        ravi = _contact(s, other, "Ravi Kumar", "priya-mehta-3b1a92", designation="Partner")
        other_id, ravi_id = other.id, ravi.id
    job_id = submit_job(session_factory, "Example Capital Advisors")
    assert run_with(session_factory, settings, job_id, full_pipeline_gateway()) == "succeeded"
    with session_factory() as s:
        ravi = s.get(Contact, ravi_id)
        assert ravi.company_id == other_id and ravi.full_name == "Ravi Kumar" and ravi.designation == "Partner"
        priya = s.scalars(select(Contact).where(Contact.full_name == "Priya Mehta")).one()
        assert priya.id != ravi_id and priya.linkedin_slug is None and priya.linkedin_url is None
        job = s.get(ResearchJob, job_id)
        assert any("LinkedIn profile for Priya Mehta already belongs to Ravi Kumar" in w for w in job.warnings)


def test_pipeline_moves_same_person_across_companies_with_history(session_factory, settings):
    with session_scope(session_factory) as s:
        other = _company(s, "Other Co", "other.test")
        priya = _contact(s, other, "Priya Mehta", "priya-mehta-3b1a92")
        other_id, priya_id = other.id, priya.id
    job_id = submit_job(session_factory, "Example Capital Advisors")
    assert run_with(session_factory, settings, job_id, full_pipeline_gateway()) == "succeeded"
    with session_factory() as s:
        moved = s.get(Contact, priya_id)
        assert moved.company_id != other_id
        change = s.scalars(select(FieldChange).where(FieldChange.entity_id == priya_id,
                                                    FieldChange.entity_type == "contact",
                                                    FieldChange.field == "company_id")).one()
        assert change.old_value == other_id and change.new_value == moved.company_id
        assert any("Moved Priya Mehta from Other Co" in w for w in s.get(ResearchJob, job_id).warnings)


# --- #5 hiring status re-research ----------------------------------------------------------------------------------

def _rerun_extraction():
    ext = load_json("structure_company.json")
    c = ext["companies"][0]
    c["hiring_status"] = "actively_hiring_interns"
    # Only the invented role remains, cited to the careers page that never mentions it.
    c["opportunities"] = [dict(c["opportunities"][2], source_ids=["S4"])]
    return ext


def _seed_stale_hiring(session_factory, locked: bool) -> int:
    with session_scope(session_factory) as s:
        c = _company(s, "Example Capital Advisors Pvt. Ltd.", "examplecapital.test",
                     website="https://www.examplecapital.test", hiring_status="actively_hiring_interns",
                     locked_fields=["hiring_status"] if locked else [])
        s.add(Opportunity(company_id=c.id, title="Old unverified role", normalized_title=normalize_title("Old role"),
                          domain="m_and_a", role_family="target", status="unverified",
                          source_url="https://www.linkedin.com/jobs/view/1234567"))
        return c.id


def _rerun(session_factory, settings, company_id):
    gw = FakeGateway(
        research=[message("company_stage_a_1.json"), message("company_stage_a_2.json"), message("people_stage_b.json")],
        structured=[structured_message(_rerun_extraction()), structured_message(load_json("structure_people.json"))])
    job_id = submit_job(session_factory, "https://www.examplecapital.test", origin=JobOrigin.rerun,
                        target_company_id=company_id)
    assert run_with(session_factory, settings, job_id, gw) == "succeeded"
    return job_id


def test_rerun_clears_unsupported_hiring_status_with_history(session_factory, settings):
    company_id = _seed_stale_hiring(session_factory, locked=False)
    job_id = _rerun(session_factory, settings, company_id)
    with session_factory() as s:
        company = s.get(Company, company_id)
        assert company.hiring_status == "unknown"
        change = s.scalars(select(FieldChange).where(FieldChange.entity_id == company_id,
                                                    FieldChange.entity_type == "company",
                                                    FieldChange.field == "hiring_status")).one()
        assert (change.old_value, change.new_value) == ("actively_hiring_interns", "unknown")
        eq = s.scalars(select(Opportunity).where(Opportunity.title == "Equity Research Intern")).one()
        assert eq.status == "unverified"
        assert any("Hiring status" in w for w in s.get(ResearchJob, job_id).warnings)


def test_rerun_respects_user_locked_hiring_status(session_factory, settings):
    company_id = _seed_stale_hiring(session_factory, locked=True)
    _rerun(session_factory, settings, company_id)
    with session_factory() as s:
        assert s.get(Company, company_id).hiring_status == "actively_hiring_interns"


# --- #6 LAN exposure -------------------------------------------------------------------------------------------------

def test_non_loopback_bind_without_password_refused(tmp_path):
    from app.security import InsecureBindError, check_bind_safety

    with pytest.raises(InsecureBindError, match="PORTAL_PASSWORD"):
        check_bind_safety("0.0.0.0", make_settings(tmp_path))
    with pytest.raises(InsecureBindError):
        check_bind_safety("192.168.1.20", make_settings(tmp_path))
    check_bind_safety("127.0.0.1", make_settings(tmp_path))
    check_bind_safety("localhost", make_settings(tmp_path))
    check_bind_safety("::1", make_settings(tmp_path))
    check_bind_safety("0.0.0.0", make_settings(tmp_path, portal_password="pw"))
    check_bind_safety("0.0.0.0", make_settings(tmp_path, allow_insecure_lan=True))


def test_app_startup_refuses_lan_bind_without_password(tmp_path):
    app = create_app(make_settings(tmp_path, host="0.0.0.0"))
    with pytest.raises(Exception, match="PORTAL_PASSWORD"):
        with TestClient(app):
            pass


def test_serve_entrypoint_exits_with_clear_message(tmp_path, monkeypatch, capsys):
    from app import serve

    calls = []
    monkeypatch.setattr(serve, "_run_uvicorn", lambda host, port: calls.append((host, port)))
    monkeypatch.setattr(serve, "get_settings", lambda: make_settings(tmp_path, host="0.0.0.0", port=8123))
    with pytest.raises(SystemExit) as exc:
        serve.main()
    assert exc.value.code == 2 and calls == []
    assert "Refusing to listen on 0.0.0.0" in capsys.readouterr().err
    monkeypatch.setattr(serve, "get_settings", lambda: make_settings(tmp_path, port=8123))
    serve.main()
    assert calls == [("127.0.0.1", 8123)]


def test_start_script_defaults_to_loopback():
    from app.config import PORTAL_ROOT

    script = (PORTAL_ROOT / "start.sh").read_text(encoding="utf-8")
    assert 'HOST="${HOST:-127.0.0.1}"' in script
    assert "--host 0.0.0.0" not in script


# --- #7 derived fields respect locks ------------------------------------------------------------------------------

def test_derived_fields_not_recomputed_when_parent_locked(db):
    co = _company(db, "My Name", "mine.test", website="https://mine.test", locked_fields=["name", "website"])
    merge_entity(db, EntityType.company, co, {"name": "Research Name", "normalized_name": "research name",
                                              "website": "https://theirs.test", "domain": "theirs.test"}, None)
    assert (co.name, co.normalized_name, co.website, co.domain) == ("My Name", "my name", "https://mine.test",
                                                                   "mine.test")
    ct = _contact(db, co, "Priya Mehta", "priya-user-set", linkedin_url="https://www.linkedin.com/in/priya-user-set",
                  locked_fields=["linkedin_url", "full_name"])
    merge_entity(db, EntityType.contact, ct, {"linkedin_url": "https://www.linkedin.com/in/other",
                                              "linkedin_slug": "other", "full_name": "P. Mehta",
                                              "normalized_name": "p mehta"}, None)
    assert (ct.linkedin_slug, ct.normalized_name) == ("priya-user-set", "priya mehta")
    o = Opportunity(company_id=co.id, title="User Title", normalized_title="user title", domain="m_and_a",
                    application_url="https://mine.test/jobs/1234", application_url_key="https://mine.test/jobs/1234",
                    source_url="https://mine.test/careers", locked_fields=["title", "application_url"])
    db.add(o)
    db.flush()
    merge_entity(db, EntityType.opportunity, o, {"title": "Other", "normalized_title": "other",
                                                 "application_url": "https://x.test/jobs/9999",
                                                 "application_url_key": "https://x.test/jobs/9999"}, None)
    assert (o.normalized_title, o.application_url_key) == ("user title", "https://mine.test/jobs/1234")


def test_editing_website_locks_domain(client):
    sf = client.app.state.session_factory
    with session_scope(sf) as s:
        cid = _company(s, "Acme", "acme.test", website="https://acme.test").id
    r = client.patch(f"/api/companies/{cid}", json={"website": "https://mine.test"})
    assert r.status_code == 200
    with sf() as s:
        c = s.get(Company, cid)
        assert c.domain == "mine.test" and {"website", "domain"} <= set(c.locked_fields)


# --- #8 cost of unpriced models ----------------------------------------------------------------------------------

def test_unpriced_model_keeps_cost_and_daily_cap(session_factory, settings):
    job_id = submit_job(session_factory, "Example Capital")
    ctx = JobContext(job_id, gateway=None, settings=settings, session_factory=session_factory)
    ctx.add_usage(structured_message("{}", model="claude-sonnet-5-5"))
    known = float(ctx.estimated_cost())
    ctx.add_usage(structured_message("{}", model="claude-future-9-9"))
    cost = ctx.estimated_cost()
    assert cost is not None and float(cost) > known
    # priced at the highest known rate (opus: 3000 in x $4/M + 800 out x $20/M = $0.028)
    assert float(cost) == pytest.approx(known + 0.028, abs=1e-4)
    with session_factory() as s:
        assert s.get(ResearchJob, job_id).estimated_cost_usd is not None
    assert any("claude-future-9-9" in w for w in ctx.warnings)


# --- #9 jobs stuck in running ----------------------------------------------------------------------------------------

def test_cancel_terminal_write_retried_on_operational_error(session_factory, settings, monkeypatch):
    job_id = submit_job(session_factory, "Example Capital Advisors")
    original = Pipeline._common_final
    calls = {"n": 0}

    def flaky(self, s, job):
        calls["n"] += 1
        if calls["n"] == 1:
            raise OperationalError("UPDATE research_jobs", {}, Exception("database is locked"))
        return original(self, s, job)

    monkeypatch.setattr(Pipeline, "_common_final", flaky)
    with session_factory() as s:
        s.get(ResearchJob, job_id).cancel_requested = True
        s.commit()
    assert run_with(session_factory, settings, job_id, FakeGateway()) == "cancelled"
    with session_factory() as s:
        assert s.get(ResearchJob, job_id).status == "cancelled"
    assert calls["n"] == 2


def test_failed_terminal_write_retried(session_factory, settings, monkeypatch):
    job_id = submit_job(session_factory, "Example Capital Advisors")
    original = Pipeline._common_final
    calls = {"n": 0}

    def flaky(self, s, job):
        calls["n"] += 1
        if calls["n"] == 1:
            raise OperationalError("UPDATE research_jobs", {}, Exception("database is locked"))
        return original(self, s, job)

    monkeypatch.setattr(Pipeline, "_common_final", flaky)
    gw = FakeGateway(research=[message("company_stage_a_1.json", stop_reason="refusal",
                                       stop_details={"type": "refusal", "category": "cyber", "explanation": "x"})])
    assert run_with(session_factory, settings, job_id, gw) == "failed"
    with session_factory() as s:
        assert s.get(ResearchJob, job_id).status == "failed"


def test_worker_force_fails_job_left_running(session_factory, settings, monkeypatch):
    import app.research.pipeline as pipeline_mod

    job_id = submit_job(session_factory, "Example Capital Advisors")
    claimed = claim_next_job(session_factory, "w")
    assert claimed == job_id
    monkeypatch.setattr(pipeline_mod, "run_job", lambda *a, **k: "running")  # returned without a terminal write
    worker = ResearchWorker(settings, session_factory, gateway_factory=lambda s: FakeGateway())
    worker.process_job(job_id, None)
    with session_factory() as s:
        job = s.get(ResearchJob, job_id)
        assert job.status == "failed" and job.error_code == "internal_error" and job.finished_at is not None

    job2 = submit_job(session_factory, "Second Capital")
    claim_next_job(session_factory, "w")

    def boom(*a, **k):
        raise RuntimeError("worker bug")

    monkeypatch.setattr(pipeline_mod, "run_job", boom)
    worker.process_job(job2, None)
    with session_factory() as s:
        assert s.get(ResearchJob, job2).status == "failed"


def test_worker_sweep_recovers_stale_running_jobs(session_factory, tmp_path):
    settings = make_settings(tmp_path, anthropic_api_key="k", job_stale_after_seconds=60)
    stale = submit_job(session_factory, "Stale Capital")
    dead = submit_job(session_factory, "Dead Capital")
    fresh = submit_job(session_factory, "Fresh Capital")
    for _ in range(3):
        claim_next_job(session_factory, "w")
    with session_factory() as s:
        old = utcnow() - timedelta(seconds=600)
        s.get(ResearchJob, stale).heartbeat_at = old
        s.get(ResearchJob, dead).heartbeat_at = old
        s.get(ResearchJob, dead).attempts = settings.job_max_attempts
        s.commit()
    worker = ResearchWorker(settings, session_factory)
    assert worker.sweep_stale_jobs() == {"requeued": 1, "failed": 1}
    with session_factory() as s:
        assert s.get(ResearchJob, stale).status == "queued"
        assert s.get(ResearchJob, dead).status == "failed"
        assert s.get(ResearchJob, fresh).status == "running"


def test_unexpected_error_saving_people_gives_partial(session_factory, settings, monkeypatch):
    import app.research.pipeline as pipeline_mod

    def boom(*a, **k):
        raise RuntimeError("bug while saving people")

    monkeypatch.setattr(pipeline_mod, "validate_people", boom)
    job_id = submit_job(session_factory, "Example Capital Advisors")
    assert run_with(session_factory, settings, job_id, full_pipeline_gateway()) == "partial"
    with session_factory() as s:
        job = s.get(ResearchJob, job_id)
        assert job.error_code == "internal_error"
        assert s.scalars(select(Company).where(Company.domain == "examplecapital.test")).one() is not None
        assert s.scalars(select(Opportunity)).first() is not None


# --- #10 LinkedIn / broker block is not overridable ----------------------------------------------------------------

def test_linkedin_and_brokers_always_blocked(tmp_path):
    settings = make_settings(tmp_path, research_fetch_blocked_domains="example.org",
                             research_search_blocked_domains="example.org")
    search, fetch = build_web_tools(settings, 5, 5)
    for d in ("linkedin.com", "www.linkedin.com", "lnkd.in", "rocketreach.co", "zoominfo.com", "apollo.io",
              "example.org"):
        assert d in fetch["blocked_domains"]
    assert "zoominfo.com" in search["blocked_domains"] and "linkedin.com" not in search["blocked_domains"]
    assert len(fetch["blocked_domains"]) == len(set(fetch["blocked_domains"]))


# --- #11 session revocation ---------------------------------------------------------------------------------------

def test_changing_password_revokes_existing_sessions(tmp_path):
    common = dict(session_secret="fixed-secret")
    app = create_app(make_settings(tmp_path, portal_password="old password", **common))
    with TestClient(app) as c:
        assert c.post("/api/auth/login", json={"password": "old password"}).status_code == 204
        cookie = c.cookies.get("portal_session")
        assert c.get("/api/companies").status_code == 200
    app2 = create_app(make_settings(tmp_path, portal_password="new password", **common))
    with TestClient(app2) as c2:
        c2.cookies.set("portal_session", cookie)
        assert c2.get("/api/companies").status_code == 401
    app3 = create_app(make_settings(tmp_path, portal_password="old password", **common))
    with TestClient(app3) as c3:
        c3.cookies.set("portal_session", cookie)
        assert c3.get("/api/companies").status_code == 200


def test_legacy_token_without_password_version_rejected(tmp_path):
    from app.security import COOKIE_NAME, serializer

    settings = make_settings(tmp_path, portal_password="pw", session_secret="fixed-secret")
    legacy = serializer(settings).dumps({"v": 1})
    with TestClient(create_app(settings)) as c:
        c.cookies.set(COOKIE_NAME, legacy)
        assert c.get("/api/companies").status_code == 401


# --- #12 cancel of a queued job races the worker -------------------------------------------------------------------

def test_cancel_queued_job_claimed_meanwhile_sets_cancel_requested(session_factory):
    job_id = submit_job(session_factory, "Race Capital")
    s = session_factory()
    try:
        job = s.get(ResearchJob, job_id)
        assert job.status == "queued"
        assert claim_next_job(session_factory, "worker-1") == job_id  # the worker wins the race
        job_service.cancel_job(s, job)  # stale object still says queued
    finally:
        s.close()
    with session_factory() as s2:
        job = s2.get(ResearchJob, job_id)
        assert job.status == "running" and job.cancel_requested is True and job.finished_at is None


# --- #13 chunked bodies --------------------------------------------------------------------------------------------

def test_chunked_body_over_limit_rejected(client):
    def chunks():
        for _ in range(40):
            yield b"x" * 8192  # 320 KB in total, no Content-Length

    r = client.post("/api/research/jobs", content=chunks(), headers={"content-type": "application/json"})
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "payload_too_large"
    small = client.post("/api/research/classify", content=iter([b'{"text": "Example Capital"}']),
                        headers={"content-type": "application/json"})
    assert small.status_code == 200


def test_worker_loop_sweeps_periodically(session_factory, tmp_path):
    settings = make_settings(tmp_path, anthropic_api_key="k", job_stale_after_seconds=60, worker_poll_seconds=0.05)
    job_id = submit_job(session_factory, "Orphan Capital")
    claim_next_job(session_factory, "dead-worker")
    with session_factory() as s:
        s.get(ResearchJob, job_id).heartbeat_at = utcnow() - timedelta(seconds=600)
        s.get(ResearchJob, job_id).attempts = settings.job_max_attempts
        s.commit()
    worker = ResearchWorker(settings, session_factory, gateway_factory=lambda s: FakeGateway())
    worker.start()
    try:
        deadline = time.time() + 5
        status = None
        while time.time() < deadline:
            with session_factory() as s:
                status = s.get(ResearchJob, job_id).status
            if status == "failed":
                break
            time.sleep(0.05)
        assert status == "failed"
    finally:
        worker.stop()
