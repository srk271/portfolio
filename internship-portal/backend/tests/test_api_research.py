"""Research endpoints: classify, submit (503/422/429/skips), list filters, detail, events, cancel, retry."""

from __future__ import annotations

from sqlalchemy import select

from app.models import ResearchJob
from tests.conftest import make_settings


def _err(r, status, code):
    assert r.status_code == status, r.text
    body = r.json()
    assert set(body) == {"error"} and body["error"]["code"] == code
    assert set(body["error"]) == {"code", "message", "details"}
    return body["error"]


def test_missing_key_returns_503_and_creates_nothing(client_no_key):
    err = _err(client_no_key.post("/api/research/jobs", json={"text": "KPMG"}), 503, "anthropic_not_configured")
    assert err["details"] == {"missing": ["ANTHROPIC_API_KEY"]}
    assert "ANTHROPIC_API_KEY" in err["message"]
    assert client_no_key.get("/api/research/jobs").json()["total"] == 0
    s = client_no_key.get("/api/settings").json()
    assert s["anthropic"]["configured"] is False and s["anthropic"]["setup_hint"].startswith("Create internship-portal/.env")
    assert client_no_key.get("/api/dashboard/overview").json()["anthropic_configured"] is False
    # classification preview still works without a key
    assert client_no_key.post("/api/research/classify", json={"text": "KPMG"}).status_code == 200


def test_classify_preview(client):
    r = client.post("/api/research/classify", json={"text": "KPMG\n\nPriya Mehta\nhttps://www.linkedin.com/in/a-b-1234"})
    lines = r.json()["lines"]
    assert [l["line_number"] for l in lines] == [1, 3, 4]
    assert lines[0]["input_type"] == "company_name" and lines[0]["extracted"]["company_name"] == "KPMG"
    assert lines[1]["input_type"] is None and lines[1]["candidates"] == ["person_name", "company_name"]
    assert lines[2]["input_type"] == "linkedin_profile_url" and lines[2]["extracted"]["person_name"] is None


def test_submit_jobs_with_skips(client):
    text = "Example Capital Advisors\n\n  example   capital advisors \nhttps://www.linkedin.com/in/priya-mehta-3b1a92\n" + "x" * 2001
    r = client.post("/api/research/jobs", json={"text": text})
    assert r.status_code == 202, r.text
    body = r.json()
    assert len(body["jobs"]) == 2
    job = body["jobs"][0]
    assert job["display_id"] == f"JOB-{job['id']:06d}" and job["status"] == "queued"
    assert job["current_message"] == "Waiting in queue" and job["counts"] == {"companies": 0, "contacts": 0,
                                                                            "opportunities": 0}
    assert job["created_at"].endswith("Z") and job["batch_id"] == body["batch_id"]
    assert body["jobs"][1]["input_type"] == "linkedin_profile_url"
    assert [(s["line_number"], s["reason"]) for s in body["skipped"]] == [(3, "duplicate_in_batch"), (5, "too_long")]
    again = client.post("/api/research/jobs", json={"text": "Example Capital Advisors"}).json()
    assert again["jobs"] == [] and again["skipped"][0]["reason"] == "already_active"
    assert again["skipped"][0]["existing_job_id"] == job["id"]
    _err(client.post("/api/research/jobs", json={"text": " \n \n"}), 422, "validation_error")
    _err(client.post("/api/research/jobs", json={}), 422, "validation_error")


def test_over_limit_and_daily_limits(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import create_app

    app = create_app(make_settings(tmp_path, anthropic_api_key="k", research_max_inputs_per_batch=2,
                                   research_daily_job_limit=3))
    with TestClient(app) as c:
        r = c.post("/api/research/jobs", json={"text": "Alpha Capital\nBeta Capital\nGamma Capital"}).json()
        assert len(r["jobs"]) == 2 and r["skipped"][0]["reason"] == "over_limit"
        err = _err(c.post("/api/research/jobs", json={"text": "Delta Capital\nEpsilon Capital"}), 429,
                   "daily_limit_reached")
        assert err["details"]["limit"] == "jobs" and err["details"]["value"] == 3
        assert err["details"]["resets_at"].endswith("Z")
        assert c.post("/api/research/jobs", json={"text": "Delta Capital"}).status_code == 202
        with app.state.session_factory() as s:
            s.scalars(select(ResearchJob)).first().estimated_cost_usd = 99
            s.commit()
    app2 = create_app(make_settings(tmp_path, anthropic_api_key="k"))
    with TestClient(app2) as c:
        err = _err(c.post("/api/research/jobs", json={"text": "Zeta Capital"}), 429, "daily_limit_reached")
        assert err["details"]["limit"] == "cost"


def test_list_filters_sort_pagination(client):
    client.post("/api/research/jobs", json={"text": "Alpha Capital\nBeta Capital\nhttps://www.linkedin.com/in/a-b-1234"})
    r = client.get("/api/research/jobs", params={"page_size": 2}).json()
    assert (r["total"], r["pages"], len(r["items"])) == (3, 2, 2)
    assert r["items"][0]["input_text"].startswith("https://")  # default -created_at, id desc tie-break
    assert len(client.get("/api/research/jobs", params={"page": 2, "page_size": 2}).json()["items"]) == 1
    assert client.get("/api/research/jobs", params={"page": 9}).json()["items"] == []
    assert client.get("/api/research/jobs", params={"q": "beta"}).json()["total"] == 1
    assert client.get("/api/research/jobs", params={"input_type": "linkedin_profile_url"}).json()["total"] == 1
    assert client.get("/api/research/jobs", params={"status": "queued,running"}).json()["total"] == 3
    assert client.get("/api/research/jobs", params={"origin": "rerun"}).json()["total"] == 0
    asc = client.get("/api/research/jobs", params={"sort": "created_at"}).json()["items"]
    assert asc[0]["input_text"] == "Alpha Capital"
    _err(client.get("/api/research/jobs", params={"status": "bogus"}), 422, "validation_error")
    _err(client.get("/api/research/jobs", params={"sort": "nope"}), 422, "validation_error")
    _err(client.get("/api/research/jobs", params={"page_size": 101}), 422, "validation_error")


def test_detail_events_cancel_retry(populated):
    client, job_id, _ = populated
    d = client.get(f"/api/research/jobs/{job_id}").json()
    assert d["status"] == "succeeded" and d["progress_percent"] == 100
    assert d["classification"]["company_name"] == "Example Capital Advisors"
    assert d["usage"]["web_search_requests"] == 3 and d["usage"]["estimated_cost_usd"] > 0
    assert len(d["results"]["contacts"]) == 3 and d["results"]["companies"][0]["exists"] is True
    opp = next(o for o in d["results"]["opportunities"] if o["label"].startswith("Summer"))
    assert opp["subtitle"] == "M&A · Currently Open" and opp["score"] == 9
    assert {"S1", "S4"} <= {e["id"] for e in d["ledger"]}
    assert d["events"] == sorted(d["events"], key=lambda e: e["id"])
    first_id = d["events"][0]["id"]
    ev = client.get(f"/api/research/jobs/{job_id}/events", params={"after_id": first_id}).json()["items"]
    assert ev and all(e["id"] > first_id for e in ev)
    _err(client.post(f"/api/research/jobs/{job_id}/cancel"), 409, "job_not_cancellable")
    _err(client.get("/api/research/jobs/999999"), 404, "not_found")

    retried = client.post(f"/api/research/jobs/{job_id}/retry")
    _err(retried, 409, "job_not_retryable")  # succeeded jobs are not retryable

    queued = client.post("/api/research/jobs", json={"text": "Retry Capital"}).json()["jobs"][0]
    _err(client.post(f"/api/research/jobs/{queued['id']}/retry"), 409, "job_not_retryable")
    cancelled = client.post(f"/api/research/jobs/{queued['id']}/cancel")
    assert cancelled.status_code == 202 and cancelled.json()["status"] == "cancelled"
    new = client.post(f"/api/research/jobs/{queued['id']}/retry")
    assert new.status_code == 202 and new.json()["origin"] == "rerun" and new.json()["id"] != queued["id"]
    assert new.json()["batch_id"] != queued["batch_id"]


def test_cancel_running_sets_flag(client):
    from app.worker import claim_next_job

    job = client.post("/api/research/jobs", json={"text": "Running Capital"}).json()["jobs"][0]
    claim_next_job(client.app.state.session_factory, "w")
    r = client.post(f"/api/research/jobs/{job['id']}/cancel")
    assert r.status_code == 202 and r.json()["status"] == "running"
    assert client.get(f"/api/research/jobs/{job['id']}").json()["cancel_requested"] is True
