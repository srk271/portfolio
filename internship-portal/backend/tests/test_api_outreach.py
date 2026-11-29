"""Outreach tracking state machine and Automation Centre endpoints."""

from __future__ import annotations


def _err(r, status, code):
    assert r.status_code == status, r.text
    assert r.json()["error"]["code"] == code
    return r.json()["error"]


def _contact(client, name):
    return client.get("/api/contacts", params={"q": name}).json()["items"][0]


def test_outreach_threads_and_messages(populated):
    client, _, _ = populated
    rahul = _contact(client, "Rahul")
    _err(client.post("/api/outreach/threads", json={"contact_id": 999999}), 404, "not_found")
    r = client.post("/api/outreach/threads", json={"contact_id": rahul["id"], "subject": "Summer analyst programme"})
    assert r.status_code == 201
    t = r.json()
    assert t["email_address"] == "rahul.shah@examplecapital.test" and t["email_status"] == "draft"
    assert t["relationship_status"] == "cold" and t["messages"] == [] and t["contact"]["company"]["id"]
    tid = t["id"]
    _err(client.post(f"/api/outreach/threads/{tid}/messages", json={"kind": "follow_up_1"}), 400, "bad_request")
    _err(client.post(f"/api/outreach/threads/{tid}/messages", json={"kind": "reply"}), 400, "bad_request")
    m = client.post(f"/api/outreach/threads/{tid}/messages",
                    json={"kind": "initial", "subject": "Hello", "occurred_at": "2026-11-20T05:00:00Z"})
    assert m.status_code == 201
    t = m.json()
    assert t["initial_sent_on"] == "2026-11-20" and t["email_status"] == "sent"
    assert t["relationship_status"] == "contacted" and t["next_action"] == "Send follow-up 1"
    assert t["next_action_due_on"] == "2026-11-25"
    assert t["messages"][0]["direction"] == "outbound" and t["messages"][0]["status"] == "sent"
    c = client.get(f"/api/contacts/{rahul['id']}").json()
    assert c["outreach_status"] == "contacted" and c["last_contacted_on"] == "2026-11-20"
    assert c["next_follow_up_on"] == "2026-11-25" and len(c["outreach_threads"]) == 1
    _err(client.post(f"/api/outreach/threads/{tid}/messages", json={"kind": "initial"}), 400, "bad_request")
    t = client.post(f"/api/outreach/threads/{tid}/messages",
                    json={"kind": "follow_up_1", "occurred_at": "2026-11-25T05:00:00Z"}).json()
    assert t["follow_up_count"] == 1 and t["next_action_due_on"] == "2026-12-02"
    assert client.get("/api/contacts", params={"follow_up_due": "true"}).json()["total"] == 0
    t = client.post(f"/api/outreach/threads/{tid}/messages",
                    json={"kind": "reply", "body": "Happy to chat", "occurred_at": "2026-11-26T05:00:00Z"}).json()
    assert t["email_status"] == "replied" and t["relationship_status"] == "engaged"
    assert t["last_reply_on"] == "2026-11-26" and t["next_action"] == "Respond to reply"
    err = _err(client.post(f"/api/outreach/threads/{tid}/messages", json={"kind": "follow_up_2"}), 400, "bad_request")
    assert err["message"] == "A reply was logged; follow-ups stop on reply."
    t = client.post(f"/api/outreach/threads/{tid}/messages", json={"kind": "note", "body": "Call booked"}).json()
    assert t["messages"][-1]["status"] == "logged"
    c = client.get(f"/api/contacts/{rahul['id']}").json()
    assert c["outreach_status"] == "replied" and c["next_follow_up_on"] is None
    ov = client.get("/api/dashboard/overview").json()["outreach"]
    assert ov["emails_sent"] == 2 and ov["replies"] == 1

    lst = client.get("/api/outreach/threads").json()
    assert lst["total"] == 1
    assert client.get("/api/outreach/threads", params={"email_status": "replied"}).json()["total"] == 1
    assert client.get("/api/outreach/threads", params={"q": "summer analyst"}).json()["total"] == 1
    assert client.get("/api/outreach/threads", params={"company_id": rahul["company"]["id"]}).json()["total"] == 1
    assert client.get("/api/outreach/threads", params={"relationship_status": "cold"}).json()["total"] == 0
    assert client.get("/api/outreach/threads", params={"sort": "contact_name"}).status_code == 200
    p = client.patch(f"/api/outreach/threads/{tid}", json={"relationship_status": "warm", "next_action": "Send CV",
                                                          "next_action_due_on": "2026-11-27"})
    assert p.json()["relationship_status"] == "warm" and p.json()["next_action"] == "Send CV"
    assert client.get("/api/outreach/threads", params={"next_action_due": "true"}).json()["total"] == 1
    assert client.get(f"/api/outreach/threads/{tid}").json()["id"] == tid
    assert client.get("/api/automation/activity", params={"kind": "outreach_logged"}).json()["total"] == 4

    priya = _contact(client, "Priya")
    client.patch(f"/api/contacts/{priya['id']}", json={"outreach_status": "do_not_contact"})
    _err(client.post("/api/outreach/threads", json={"contact_id": priya["id"]}), 400, "bad_request")
    assert client.delete(f"/api/outreach/threads/{tid}").status_code == 204
    _err(client.get(f"/api/outreach/threads/{tid}"), 404, "not_found")


def test_follow_up_sequence(populated):
    client, _, _ = populated
    anita = _contact(client, "Anita")
    tid = client.post("/api/outreach/threads", json={"contact_id": anita["id"], "email_address": None}).json()["id"]
    assert client.get(f"/api/outreach/threads/{tid}").json()["email_address"] is None
    for kind, day in (("initial", "2026-11-01"), ("follow_up_1", "2026-11-06")):
        client.post(f"/api/outreach/threads/{tid}/messages", json={"kind": kind, "occurred_at": f"{day}T06:00:00Z"})
    t = client.post(f"/api/outreach/threads/{tid}/messages",
                    json={"kind": "follow_up_2", "occurred_at": "2026-11-13T06:00:00Z"}).json()
    assert t["follow_up_count"] == 2 and t["second_follow_up_on"] == "2026-11-13" and t["email_status"] == "sent"
    assert t["next_action"] == "Sequence complete — mark as No response if no reply by 2026-11-20"
    _err(client.post(f"/api/outreach/threads/{tid}/messages", json={"kind": "follow_up_2"}), 400, "bad_request")


def test_automation_queue(populated, tmp_path):
    client, job_id, _ = populated
    q = client.get("/api/automation/queue").json()
    assert q["total"] == 1
    item = q["items"][0]
    assert item["company"]["name"] == "Similar Co Partners" and item["suggested_by_job_id"] == job_id
    assert item["company_website"] == "https://www.similarco.test" and item["job_status"] is None
    r = client.post(f"/api/automation/queue/{item['id']}/run")
    assert r.status_code == 202
    body = r.json()
    assert body["queue_item"]["status"] == "queued" and body["queue_item"]["job_status"] == "queued"
    assert body["job"]["origin"] == "queue" and body["job"]["input_type"] == "company_website"
    assert body["job"]["target_company"]["id"] == item["company"]["id"]
    _err(client.post(f"/api/automation/queue/{item['id']}/run"), 409, "queue_item_not_pending")
    _err(client.post(f"/api/automation/queue/{item['id']}/dismiss"), 409, "queue_item_not_pending")
    # cancelling the queued job sends the item back to pending, then dismiss works
    client.post(f"/api/research/jobs/{body['job']['id']}/cancel")
    assert client.get("/api/automation/queue", params={"status": "pending"}).json()["items"][0]["status"] == "pending"
    d = client.post(f"/api/automation/queue/{item['id']}/dismiss")
    assert d.status_code == 200 and d.json()["status"] == "dismissed"
    assert client.get("/api/automation/queue").json()["total"] == 0
    assert client.get("/api/automation/queue", params={"status": "dismissed"}).json()["total"] == 1
    _err(client.post("/api/automation/queue/99999/run"), 404, "not_found")
    acts = client.get("/api/automation/activity").json()
    assert acts["page_size"] == 50 and acts["items"][0]["created_at"].endswith("Z")
    kinds = {a["kind"] for a in acts["items"]}
    assert {"queue_item_run", "queue_item_dismissed", "job_cancelled", "job_finished"} <= kinds
    _err(client.get("/api/automation/activity", params={"kind": "nope"}), 422, "validation_error")


def test_queue_run_without_key(tmp_path, populated):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.conftest import make_settings

    client, _, _ = populated
    item_id = client.get("/api/automation/queue").json()["items"][0]["id"]
    company_id = client.get("/api/companies").json()["items"][0]["id"]
    app = create_app(make_settings(tmp_path))  # same DB, no key
    with TestClient(app) as c:
        _err(c.post(f"/api/automation/queue/{item_id}/run"), 503, "anthropic_not_configured")
        _err(c.post(f"/api/companies/{company_id}/research"), 503, "anthropic_not_configured")
