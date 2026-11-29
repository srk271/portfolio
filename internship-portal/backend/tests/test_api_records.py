"""Companies, contacts and opportunities endpoints over a DB populated by one mocked pipeline run."""

from __future__ import annotations


def _err(r, status, code):
    assert r.status_code == status, r.text
    assert r.json()["error"]["code"] == code
    return r.json()["error"]


def _company_id(client, domain="examplecapital.test"):
    items = client.get("/api/companies", params={"q": domain}).json()["items"]
    return items[0]["id"]


def test_companies_list_filters_sort(populated):
    client, _, _ = populated
    r = client.get("/api/companies").json()
    assert r["total"] == 2 and r["items"][0]["name"] == "Example Capital Advisors Pvt. Ltd."  # priority desc
    top = r["items"][0]
    assert top["display_id"].startswith("CMP-") and top["priority_score"] == 10
    assert (top["contacts_count"], top["verified_emails_count"], top["opportunities_count"],
            top["open_opportunities_count"]) == (3, 1, 1, 1)
    light = r["items"][1]
    assert light["research_depth"] == "light" and light["has_pending_queue_item"] is True
    assert light["discovered_from"]["id"] == top["id"] and light["priority_score"] is None
    assert client.get("/api/companies", params={"research_depth": "light"}).json()["total"] == 1
    assert client.get("/api/companies", params={"min_priority": 9}).json()["total"] == 1
    assert client.get("/api/companies", params={"has_open_opportunities": "true"}).json()["total"] == 1
    assert client.get("/api/companies", params={"hiring_status": "actively_hiring_interns"}).json()["total"] == 1
    assert client.get("/api/companies", params={"india_presence": "india_office,unknown"}).json()["total"] == 2
    assert client.get("/api/companies", params={"industry": "Investment Banking & Advisory"}).json()["total"] == 1
    assert client.get("/api/companies", params={"discovered_from_company_id": top["id"]}).json()["total"] == 1
    names = [c["name"] for c in client.get("/api/companies", params={"sort": "name"}).json()["items"]]
    assert names == sorted(names, key=str.lower)
    assert client.get("/api/companies", params={"sort": "-contacts_count"}).json()["items"][0]["id"] == top["id"]
    assert client.get("/api/companies", params={"page_size": 1, "page": 2}).json()["items"][0]["id"] == light["id"]
    _err(client.get("/api/companies", params={"hiring_status": "nope"}), 422, "validation_error")
    f = client.get("/api/companies/facets").json()
    assert {"value": "Investment Banking & Advisory", "count": 1} in f["industries"]
    assert {v["value"] for v in f["research_depths"]} == {"full", "light"}


def test_company_detail_patch_history_delete(populated):
    client, job_id, _ = populated
    cid = _company_id(client)
    d = client.get(f"/api/companies/{cid}").json()
    assert [c["full_name"] for c in d["top_contacts"]] == ["Priya Mehta", "Rahul Shah", "Anita Rao"]
    assert len(d["contacts"]) == 3 and len(d["opportunities"]) == 2  # includes shortlisted=false
    assert any(o["shortlisted"] is False for o in d["opportunities"])
    assert d["recruitment_updates"][0]["date"] == "2026-11-01"
    assert d["similar_companies"][0]["queue_status"] == "pending"
    assert d["recent_jobs"][0]["id"] == job_id and d["active_job"] is None and d["pending_queue_item"] is None
    assert {s["field"] for s in d["sources"]} >= {"*", "website", "careers_url"}
    assert d["linkedin_url"].startswith("https://www.linkedin.com/company/")

    r = client.patch(f"/api/companies/{cid}", json={"industry": "M&A Advisory", "notes": "Call in Jan",
                                                    "priority_score": 7})
    assert r.status_code == 200
    body = r.json()
    assert body["industry"] == "M&A Advisory" and body["notes"] == "Call in Jan" and body["priority_score"] == 7
    assert set(body["locked_fields"]) == {"industry", "priority_score"}  # notes is user-owned, never locked
    r = client.patch(f"/api/companies/{cid}", json={"priority_score": None, "unlock_fields": ["industry", "zzz"]})
    assert r.json()["priority_score"] == 10 and r.json()["locked_fields"] == []
    _err(client.patch(f"/api/companies/{cid}", json={"priority_score": 11}), 422, "validation_error")
    _err(client.patch(f"/api/companies/{cid}", json={"name": "  "}), 422, "validation_error")
    _err(client.patch(f"/api/companies/{cid}", json={"bogus": 1}), 422, "validation_error")
    other = _company_id(client, "similarco.test")
    err = _err(client.patch(f"/api/companies/{other}", json={"website": "https://examplecapital.test"}), 409, "conflict")
    assert err["details"] == {"field": "website", "existing_id": cid}

    h = client.get(f"/api/companies/{cid}/history").json()
    assert h["items"][0]["change_source"] in ("user", "system")
    user_rows = [i for i in h["items"] if i["change_source"] == "user" and i["field"] == "industry"]
    assert user_rows[0]["old_value"] == "Investment Banking & Advisory" and user_rows[0]["new_value"] == "M&A Advisory"
    assert any(i["field"] == "*" and i["new_value"] == "created" for i in h["items"])
    only = client.get(f"/api/companies/{cid}/history", params={"field": "notes"}).json()
    assert only["total"] == 1

    assert client.delete(f"/api/companies/{cid}").status_code == 204
    _err(client.get(f"/api/companies/{cid}"), 404, "not_found")
    assert client.get("/api/contacts").json()["total"] == 0
    assert client.get("/api/opportunities", params={"shortlisted": "all"}).json()["total"] == 0
    j = client.get(f"/api/research/jobs/{job_id}").json()
    assert all(not c["exists"] for c in j["results"]["contacts"])  # result labels survive deletion
    assert client.get("/api/automation/activity", params={"kind": "record_deleted"}).json()["total"] == 1
    _err(client.delete(f"/api/companies/{cid}"), 404, "not_found")


def test_company_rerun(populated):
    client, _, _ = populated
    cid = _company_id(client)
    r = client.post(f"/api/companies/{cid}/research")
    assert r.status_code == 202 and r.json()["origin"] == "rerun" and r.json()["target_company"]["id"] == cid
    assert r.json()["input_type"] == "company_website" and r.json()["input_text"] == "https://www.examplecapital.test"
    err = _err(client.post(f"/api/companies/{cid}/research"), 409, "research_already_active")
    assert err["details"]["job_id"] == r.json()["id"]
    assert client.get(f"/api/companies/{cid}").json()["active_job"]["id"] == r.json()["id"]


def test_contacts_endpoints(populated):
    client, _, _ = populated
    r = client.get("/api/contacts").json()
    assert r["total"] == 3 and r["items"][0]["full_name"] == "Priya Mehta"  # relevance desc
    assert client.get("/api/contacts", params={"email_status": "verified"}).json()["total"] == 1
    assert client.get("/api/contacts", params={"q": "rahul.shah@"}).json()["total"] == 1
    assert client.get("/api/contacts", params={"q": "example capital"}).json()["total"] == 3
    assert client.get("/api/contacts", params={"role_category": "corporate_finance"}).json()["total"] == 1
    assert client.get("/api/contacts", params={"department": "m&a"}).json()["total"] == 2
    assert client.get("/api/contacts", params={"min_relevance": 8}).json()["total"] == 2
    assert client.get("/api/contacts", params={"top_only": "true"}).json()["total"] == 3
    assert client.get("/api/contacts", params={"has_email": "true"}).json()["total"] == 3
    assert client.get("/api/contacts", params={"outreach_priority": "high"}).json()["total"] == 3
    assert client.get("/api/contacts", params={"follow_up_due": "true"}).json()["total"] == 0
    names = [c["full_name"] for c in client.get("/api/contacts", params={"sort": "full_name"}).json()["items"]]
    assert names == ["Anita Rao", "Priya Mehta", "Rahul Shah"]
    f = client.get("/api/contacts/facets").json()
    assert {"value": "estimated", "count": 2} in f["email_statuses"]

    priya = next(c for c in r["items"] if c["full_name"] == "Priya Mehta")
    d = client.get(f"/api/contacts/{priya['id']}").json()
    assert d["email_pattern"] == "{first}.{last}@examplecapital.test" and d["email_status"] == "estimated"
    assert d["company_outreach_strategy"].startswith("Start with Priya") and d["sources"]

    r = client.patch(f"/api/contacts/{priya['id']}", json={"outreach_status": "do_not_contact",
                                                         "next_follow_up_on": "2026-12-05", "notes": "met at event"})
    body = r.json()
    assert body["outreach_status"] == "do_not_contact" and body["next_follow_up_on"] == "2026-12-05"
    assert body["recommended_rank"] is None and body["locked_fields"] == []
    act = client.get("/api/automation/activity", params={"kind": "record_updated"}).json()["items"]
    assert "outreach status Not contacted → Do not contact" in act[0]["message"]
    _err(client.patch(f"/api/contacts/{priya['id']}", json={"professional_email": "priya@examplecapital.test"}),
         422, "validation_error")  # email_status required
    _err(client.patch(f"/api/contacts/{priya['id']}", json={"professional_email": "p@examplecapital.test",
                                                          "email_status": "estimated"}), 422, "validation_error")
    _err(client.patch(f"/api/contacts/{priya['id']}", json={"professional_email": "not-an-email",
                                                          "email_status": "verified"}), 422, "validation_error")
    ok = client.patch(f"/api/contacts/{priya['id']}", json={"professional_email": "priya@examplecapital.test",
                                                          "email_status": "public_unverified"}).json()
    assert ok["professional_email"] == "priya@examplecapital.test" and ok["email_pattern"] is None
    assert {"professional_email", "email_status"} <= set(ok["locked_fields"])
    cleared = client.patch(f"/api/contacts/{priya['id']}", json={"professional_email": None}).json()
    assert cleared["email_status"] == "not_available" and cleared["professional_email"] is None
    others = client.get("/api/contacts", params={"q": "Rahul"}).json()["items"][0]
    err = _err(client.patch(f"/api/contacts/{others['id']}",
                            json={"linkedin_url": "https://in.linkedin.com/in/Priya-Mehta-3b1a92/"}), 409, "conflict")
    assert err["details"]["existing_id"] == priya["id"]
    _err(client.patch(f"/api/contacts/{others['id']}", json={"linkedin_url": "https://example.com/x"}), 422,
         "validation_error")
    ok = client.patch(f"/api/contacts/{others['id']}", json={"linkedin_url": "linkedin.com/in/rahul-shah-1"}).json()
    assert ok["linkedin_url"] == "https://www.linkedin.com/in/rahul-shah-1"
    h = client.get(f"/api/contacts/{priya['id']}/history").json()
    assert any(i["field"] == "outreach_status" and i["change_source"] == "user" for i in h["items"])
    assert client.delete(f"/api/contacts/{others['id']}").status_code == 204
    assert client.get("/api/contacts").json()["total"] == 2
    _err(client.get(f"/api/contacts/{others['id']}/history"), 404, "not_found")


def test_opportunities_endpoints(populated):
    client, _, _ = populated
    r = client.get("/api/opportunities").json()
    assert r["total"] == 1  # shortlisted=true is the default: the low-relevance role is hidden
    o = r["items"][0]
    assert o["days_until_deadline"] == (__import__("datetime").date(2027, 1, 15) - _today()).days
    assert o["is_stale"] is False and o["display_id"].startswith("OPP-")
    assert client.get("/api/opportunities", params={"shortlisted": "all"}).json()["total"] == 2
    assert client.get("/api/opportunities", params={"shortlisted": "false"}).json()["items"][0]["title"] == "Marketing Intern"
    _err(client.get("/api/opportunities", params={"shortlisted": "maybe"}), 422, "validation_error")
    assert client.get("/api/opportunities", params={"domain_group": "m_and_a"}).json()["total"] == 1
    assert client.get("/api/opportunities", params={"domain_group": "consulting"}).json()["total"] == 0
    assert client.get("/api/opportunities", params={"domain": "m_and_a", "status": "currently_open"}).json()["total"] == 1
    assert client.get("/api/opportunities", params={"season": "summer"}).json()["total"] == 1
    assert client.get("/api/opportunities", params={"deadline_from": "2027-01-15", "deadline_to": "2027-01-15"}).json()["total"] == 1
    assert client.get("/api/opportunities", params={"has_deadline": "false", "shortlisted": "all"}).json()["total"] == 1
    assert client.get("/api/opportunities", params={"q": "mumbai", "shortlisted": "all"}).json()["total"] == 2
    assert client.get("/api/opportunities", params={"min_relevance": 5, "shortlisted": "all"}).json()["total"] == 1
    allsorted = client.get("/api/opportunities", params={"shortlisted": "all"}).json()["items"]
    assert allsorted[0]["deadline"] == "2027-01-15" and allsorted[1]["deadline"] is None  # nulls last
    f = client.get("/api/opportunities/facets").json()
    assert f["domains"] == [{"value": "m_and_a", "count": 1}]
    assert len(client.get("/api/opportunities/facets", params={"shortlisted": "all"}).json()["domains"]) == 2

    d = client.get(f"/api/opportunities/{o['id']}").json()
    assert d["status_evidence"] == "Applications close on 15 January 2027." and d["required_skills"]
    assert {s["field"] for s in d["sources"]} == {"*", "status"}
    hidden = client.get("/api/opportunities", params={"shortlisted": "false"}).json()["items"][0]
    p = client.patch(f"/api/opportunities/{hidden['id']}", json={"shortlisted": True, "application_status": "saved"})
    assert p.status_code == 200 and p.json()["shortlisted"] is True and p.json()["locked_fields"] == ["shortlisted"]
    p = client.patch(f"/api/opportunities/{o['id']}", json={"status": "closed", "deadline": None})
    assert p.json()["status"] == "closed" and p.json()["deadline"] is None
    assert set(p.json()["locked_fields"]) == {"status", "deadline"}
    _err(client.patch(f"/api/opportunities/{o['id']}", json={"status": "bogus"}), 422, "validation_error")
    h = client.get(f"/api/opportunities/{o['id']}/history").json()
    assert {"status", "deadline"} <= {i["field"] for i in h["items"] if i["change_source"] == "user"}
    assert client.delete(f"/api/opportunities/{o['id']}").status_code == 204
    _err(client.get(f"/api/opportunities/{o['id']}"), 404, "not_found")


def _today():
    from datetime import datetime
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def test_overview_with_data(populated):
    client, _, _ = populated
    o = client.get("/api/dashboard/overview").json()
    assert o["totals"]["companies"] == 2 and o["totals"]["companies_full"] == 1 and o["totals"]["contacts"] == 3
    assert (o["totals"]["verified_emails"], o["totals"]["estimated_emails"]) == (1, 2)
    assert o["totals"]["opportunities_shortlisted"] == 1 and o["totals"]["active_opportunities"] == 1
    assert o["domain_groups"] == {"finance": 0, "m_and_a": 1, "private_equity": 0, "consulting": 0, "strategy": 0}
    assert len(o["domain_counts"]) == 12 and o["domain_counts"]["m_and_a"] == 1
    assert o["research"]["pending_queue_items"] == 1 and o["research"]["jobs_last_7_days"] == 1
    assert o["research"]["cost_last_7_days_usd"] > 0 and o["research"]["last_job_finished_at"].endswith("Z")
    assert len(o["upcoming_deadlines"]) == 1 and o["top_companies"][0]["priority_score"] == 10
    assert len(o["recent_jobs"]) == 1
