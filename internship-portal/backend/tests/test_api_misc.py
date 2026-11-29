"""Health, auth, settings, error envelope, body limit and SPA serving."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import make_settings


def test_health_and_auth_disabled(client):
    assert client.get("/api/health").json() == {"status": "ok", "version": "0.1.0"}
    assert client.get("/api/auth/status").json() == {"auth_enabled": False, "authenticated": True}
    r = client.post("/api/auth/login", json={"password": "x"})
    assert r.status_code == 204 and "set-cookie" not in r.headers
    assert client.post("/api/auth/logout").status_code == 204


def test_settings_never_returns_secrets(tmp_path):
    secret = "sk-ant-secret-value-123"
    app = create_app(make_settings(tmp_path, anthropic_api_key=secret, portal_password="pw-secret",
                                   session_secret="session-secret"))
    with TestClient(app) as c:
        c.post("/api/auth/login", json={"password": "pw-secret"})
        r = c.get("/api/settings")
        text = r.text
        assert secret not in text and "pw-secret" not in text and "session-secret" not in text
        s = r.json()
        assert s["anthropic"]["configured"] is True and s["anthropic"]["setup_hint"] is None
        assert s["integrations"]["gmail"] == {"connected": False, "available_in_phase": 4,
                                              "description": s["integrations"]["gmail"]["description"]}
        assert s["integrations"]["google_sheets"]["available_in_phase"] == 6
        assert s["integrations"]["anthropic"]["connected"] is True
        assert s["database"]["backend"] == "sqlite" and s["auth"]["enabled"] is True
        assert s["worker"] == {"enabled": False, "alive": False, "concurrency": 1}
        assert s["research_limits"]["max_searches_per_job"] == 20
        assert s["usage_today"] == {"jobs": 0, "estimated_cost_usd": 0.0}


def test_password_auth(tmp_path):
    app = create_app(make_settings(tmp_path, portal_password="correct horse"))
    with TestClient(app) as c:
        assert c.get("/api/health").status_code == 200
        assert c.get("/api/auth/status").json() == {"auth_enabled": True, "authenticated": False}
        r = c.get("/api/companies")
        assert r.status_code == 401 and r.json()["error"]["code"] == "auth_required"
        r = c.post("/api/auth/login", json={"password": "wrong"})
        assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_credentials"
        r = c.post("/api/auth/login", json={"password": "correct horse"})
        assert r.status_code == 204
        cookie = r.headers["set-cookie"]
        assert "portal_session=" in cookie and "HttpOnly" in cookie and "samesite=lax" in cookie.lower()
        assert "Max-Age=1209600" in cookie
        assert c.get("/api/companies").status_code == 200
        assert c.get("/api/auth/status").json()["authenticated"] is True
        assert (tmp_path / "data" / ".session_secret").exists()
        c.post("/api/auth/logout")
        assert c.get("/api/companies").status_code == 401


def test_error_envelope(client):
    r = client.get("/api/does-not-exist")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    r = client.post("/api/does-not-exist", json={})
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    r = client.get("/api/companies/abc")
    assert r.status_code == 422 and r.json()["error"]["details"]["fields"][0]["loc"] == ["path", "company_id"]
    r = client.get("/api/companies/12345")
    assert r.json() == {"error": {"code": "not_found", "message": "Company 12345 not found.",
                                  "details": {"resource": "company", "id": 12345}}}
    assert client.get("/api/research/jobs/999").json()["error"]["message"] == "Research job 999 not found."
    r = client.post("/api/research/classify", content=b"x" * (256 * 1024 + 1),
                    headers={"content-type": "application/json"})
    assert r.status_code == 413 and r.json()["error"]["code"] == "payload_too_large"
    r = client.delete("/api/health")  # wrong method on an API path -> JSON envelope, never the SPA
    assert r.status_code in (404, 405) and "error" in r.json()


def test_unhandled_error_is_generic(tmp_path):
    app = create_app(make_settings(tmp_path))

    @app.get("/api/boom")
    def boom():
        raise RuntimeError("secret internals")

    app.router.routes.insert(0, app.router.routes.pop())  # before the /api catch-all
    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.get("/api/boom")
        assert r.status_code == 500 and r.json()["error"]["code"] == "internal_error"
        assert "secret internals" not in r.text


def test_spa_serving(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>portal index</html>")
    (dist / "assets" / "app.js").write_text("console.log(1)")
    (dist / "favicon.svg").write_text("<svg/>")
    app = create_app(make_settings(tmp_path, frontend_dist=str(dist)))
    with TestClient(app) as c:
        r = c.get("/")
        assert r.status_code == 200 and "portal index" in r.text and r.headers["cache-control"] == "no-cache"
        assert "portal index" in c.get("/companies/12").text  # SPA fallback
        assert c.get("/assets/app.js").text == "console.log(1)"
        assert c.get("/favicon.svg").text == "<svg/>"
        assert c.get("/../../etc/passwd").status_code in (200, 404)
        assert "root:" not in c.get("/%2e%2e/%2e%2e/etc/passwd").text
        assert c.get("/api/unknown").json()["error"]["code"] == "not_found"


def test_spa_not_built(client):
    r = client.get("/")
    assert r.status_code == 503 and "Frontend not built" in r.text
    assert client.get("/api/health").status_code == 200


def test_overview_empty_db(client):
    o = client.get("/api/dashboard/overview").json()
    assert all(v == 0 for v in o["totals"].values())
    assert set(o["domain_counts"]) == {"investment_banking", "m_and_a", "private_equity", "venture_capital",
                                       "consulting", "strategy", "corporate_finance", "equity_research",
                                       "financial_advisory", "transaction_advisory", "asset_management",
                                       "other_finance"}
    assert all(v == 0 for v in o["domain_counts"].values()) and all(v == 0 for v in o["domain_groups"].values())
    assert o["upcoming_deadlines"] == [] and o["top_companies"] == [] and o["recent_jobs"] == []
    assert o["research"]["cost_last_7_days_usd"] is None and o["research"]["last_job_finished_at"] is None
