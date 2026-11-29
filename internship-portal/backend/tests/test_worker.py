"""Worker: claim, startup recovery, pause_turn loop, real worker thread."""

from __future__ import annotations

import time

from sqlalchemy import select

from app.models import ActivityLog, ResearchJob, ResearchJobEvent
from app.models.enums import JobStep
from app.research.context import JobContext
from app.research.stage_runner import run_research_stage
from app.worker import ResearchWorker, claim_next_job, recover_interrupted_jobs
from tests.conftest import make_settings, submit_job
from tests.fakes import FakeGateway, full_pipeline_gateway, message


def test_claim_is_atomic_and_ordered(session_factory):
    j1 = submit_job(session_factory, "First Capital")
    j2 = submit_job(session_factory, "Second Capital")
    assert claim_next_job(session_factory, "w:1") == j1
    assert claim_next_job(session_factory, "w:2") == j2
    assert claim_next_job(session_factory, "w:3") is None
    with session_factory() as s:
        job = s.get(ResearchJob, j1)
        assert job.status == "running" and job.attempts == 1 and job.worker_id == "w:1" and job.started_at
        assert job.current_step == JobStep.classify  # a running job never shows "Waiting in queue"


def test_startup_recovery_requeues_or_fails(session_factory, settings):
    j1 = submit_job(session_factory, "Interrupted Capital")
    j2 = submit_job(session_factory, "Twice Interrupted Capital")
    claim_next_job(session_factory, "w")
    claim_next_job(session_factory, "w")
    with session_factory() as s:
        s.get(ResearchJob, j2).attempts = 2
        s.commit()
    assert recover_interrupted_jobs(session_factory, settings) == {"requeued": 1, "failed": 1}
    with session_factory() as s:
        a, b = s.get(ResearchJob, j1), s.get(ResearchJob, j2)
        assert (a.status, a.current_step, a.worker_id) == ("queued", "queued", None)
        assert (b.status, b.error_code) == ("failed", "interrupted")
        msgs = [e.message for e in s.scalars(select(ResearchJobEvent).where(ResearchJobEvent.job_id == j1))]
        assert "Re-queued after server restart" in msgs
        assert s.scalars(select(ActivityLog).where(ActivityLog.kind == "job_requeued")).first() is not None


def test_requeue_on_app_startup(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import create_app

    settings = make_settings(tmp_path, anthropic_api_key="test-key")
    app = create_app(settings)
    with TestClient(app):
        sf = app.state.session_factory
        job_id = submit_job(sf, "Restart Capital")
        claim_next_job(sf, "old-worker")
    app2 = create_app(settings)  # simulated restart
    with TestClient(app2) as c:
        job = c.get(f"/api/research/jobs/{job_id}").json()
        assert job["status"] == "queued" and job["attempts"] == 1
        assert any(e["message"] == "Re-queued after server restart" for e in job["events"])


def _ctx(session_factory, settings, gw, job_id):
    return JobContext(job_id, gateway=gw, settings=settings, session_factory=session_factory, sleep=lambda s: None)


def test_pause_turn_appends_content_unchanged_and_stops_at_cap(session_factory, tmp_path):
    settings = make_settings(tmp_path, anthropic_api_key="k", research_max_continuations=2)
    job_id = submit_job(session_factory, "Example Capital")
    paused = [message("company_stage_a_1.json") for _ in range(3)]
    gw = FakeGateway(research=list(paused))
    ctx = _ctx(session_factory, settings, gw, job_id)
    result = run_research_stage(ctx, JobStep.research_company, "SYSTEM", "USER", 20, 20, (5, 40))
    assert len(gw.research_calls) == 3  # initial + 2 continuations
    assert [c["n_messages"] for c in gw.research_calls] == [1, 2, 3]
    last = gw.research_calls[-1]["messages"]
    assert last[0] == {"role": "user", "content": "USER"}
    assert last[1] == {"role": "assistant", "content": paused[0].content}  # unchanged, no extra user text
    assert all(m["role"] == "assistant" for m in last[1:])
    assert any("stopped after 2 continuations" in w for w in ctx.warnings) and ctx.degraded
    assert len(result.responses) == 3


def test_pause_turn_then_end_turn(session_factory, settings):
    job_id = submit_job(session_factory, "Example Capital")
    gw = FakeGateway(research=[message("company_stage_a_1.json"), message("company_stage_a_2.json")])
    ctx = _ctx(session_factory, settings, gw, job_id)
    result = run_research_stage(ctx, JobStep.research_company, "SYSTEM", "USER", 12, 9, (5, 40))
    assert len(gw.research_calls) == 2 and not ctx.degraded
    assert result.report.startswith("# COMPANY RESEARCH REPORT")
    with session_factory() as s:
        job = s.get(ResearchJob, job_id)
        assert job.web_search_requests == 2 and job.web_fetch_requests == 1


def test_tool_budget_stops_continuations(session_factory, settings):
    job_id = submit_job(session_factory, "Example Capital")
    gw = FakeGateway(research=[message("company_stage_a_1.json"), message("company_stage_a_1.json")])
    ctx = _ctx(session_factory, settings, gw, job_id)
    run_research_stage(ctx, JobStep.research_company, "S", "U", 1, 0, (5, 40))  # 2 calls >= 1.5 x 1
    assert len(gw.research_calls) == 1
    assert any("tool budget exhausted" in w for w in ctx.warnings)


def test_job_token_cap(session_factory, tmp_path):
    settings = make_settings(tmp_path, anthropic_api_key="k", research_max_input_tokens_per_job=1000)
    job_id = submit_job(session_factory, "Example Capital")
    gw = FakeGateway(research=[message("company_stage_a_1.json"), message("company_stage_a_2.json")])
    ctx = _ctx(session_factory, settings, gw, job_id)
    run_research_stage(ctx, JobStep.research_company, "S", "U", 12, 9, (5, 40))
    assert len(gw.research_calls) == 1 and ctx.budget_code == "budget_exhausted"


def test_worker_thread_runs_job_end_to_end(session_factory, settings):
    gw = full_pipeline_gateway()
    worker = ResearchWorker(settings, session_factory, gateway_factory=lambda s: gw)
    job_id = submit_job(session_factory, "Example Capital Advisors")
    worker.start()
    try:
        worker.notify()
        deadline = time.time() + 20
        status = None
        while time.time() < deadline:
            with session_factory() as s:
                status = s.get(ResearchJob, job_id).status
            if status in ("succeeded", "partial", "failed"):
                break
            time.sleep(0.1)
        assert status == "succeeded"
        assert worker.is_alive()
    finally:
        worker.stop()
    assert not worker.is_alive()
