"""Excel export (DATABASE.md §6)."""

from __future__ import annotations

from io import BytesIO

from openpyxl import load_workbook

from app.models import Company
from app.services.sheet_rows import (
    COMPANY_COLUMNS,
    CONTACT_COLUMNS,
    HISTORY_COLUMNS,
    OPPORTUNITY_COLUMNS,
    OUTREACH_COLUMNS,
)

EXPECTED = {
    "Companies Database": ["Company ID", "Company Name", "Official Website", "Industry", "Company Description",
                           "Headquarters", "Office Locations", "Relevant Departments", "Hiring Status",
                           "Internship Availability", "Careers Page", "Research Date", "Last Updated",
                           "Priority Score", "Research Notes"],
    "People and Contacts": ["Contact ID", "Full Name", "Company", "Designation", "Department", "LinkedIn URL",
                            "Professional Email", "Contact Number", "Email Verification Status",
                            "Professional Background", "Location", "Relevance Score", "Outreach Priority",
                            "Outreach Status", "Last Contacted", "Next Follow-up Date", "Source URL"],
    "Internship Opportunities": ["Company", "Internship Title", "Domain", "Job Description", "Required Skills",
                                 "Qualifications", "Location", "Duration", "Stipend", "Application Deadline",
                                 "Application Link", "Hiring Status", "Relevance Score", "Last Verified Date"],
    "Email Outreach Tracker": ["Contact Name", "Company", "Designation", "Email Address", "Email Subject",
                               "Initial Email Date", "Email Status", "Follow-up Count", "First Follow-up Date",
                               "Second Follow-up Date", "Last Reply", "Next Action", "Relationship Status",
                               "Communication History"],
    "Research History": ["Input Provided", "Input Type", "Research Date", "Companies Discovered",
                         "Contacts Discovered", "Opportunities Found", "Research Summary", "Pending Tasks",
                         "Research Status"],
}


def _wb(client, **params):
    r = client.get("/api/export/xlsx", params=params)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert r.headers["content-disposition"].startswith('attachment; filename="internship-portal-')
    return load_workbook(BytesIO(r.content))


def _headers(ws):
    return [c.value for c in ws[1]]


def test_empty_db_header_only_sheets(client):
    wb = _wb(client)
    assert wb.sheetnames == list(EXPECTED)
    for name, headers in EXPECTED.items():
        ws = wb[name]
        assert _headers(ws) == headers and ws.max_row == 1
        assert ws.freeze_panes == "A2" and ws.auto_filter.ref.endswith("1")
    assert [c.header for c in COMPANY_COLUMNS] == EXPECTED["Companies Database"]
    assert [c.header for c in CONTACT_COLUMNS] == EXPECTED["People and Contacts"]
    assert [c.header for c in OPPORTUNITY_COLUMNS] == EXPECTED["Internship Opportunities"]
    assert [c.header for c in OUTREACH_COLUMNS] == EXPECTED["Email Outreach Tracker"]
    assert [c.header for c in HISTORY_COLUMNS] == EXPECTED["Research History"]


def test_populated_export(populated):
    client, _, _ = populated
    contact = client.get("/api/contacts", params={"q": "Rahul"}).json()["items"][0]
    tid = client.post("/api/outreach/threads", json={"contact_id": contact["id"], "subject": "Hello"}).json()["id"]
    client.post(f"/api/outreach/threads/{tid}/messages", json={"kind": "initial", "subject": "Hello", "occurred_at": "2026-11-20T05:00:00Z"})
    client.post(f"/api/outreach/threads/{tid}/messages", json={"kind": "note", "occurred_at": "2026-11-21T05:00:00Z"})
    with client.app.state.session_factory() as s:
        s.add(Company(name="=HYPERLINK(\"http://evil.test\",\"x\")", normalized_name="evil",
                      website="javascript:alert(1)", notes="-cmd|' /C calc'!A0"))
        s.commit()
    wb = _wb(client)
    assert wb.sheetnames == list(EXPECTED)
    comp = wb["Companies Database"]
    header = comp["A1"]
    assert header.font.bold and header.font.color.rgb.endswith("FFFFFF") and header.fill.fgColor.rgb.endswith("1F3864")
    assert comp.row_dimensions[1].height == 30
    assert comp.column_dimensions["E"].width == 60 and comp.column_dimensions["A"].width == 12
    assert comp.auto_filter.ref == f"A1:O{comp.max_row}"
    row2 = [c.value for c in comp[2]]
    assert row2[1] == "Example Capital Advisors Pvt. Ltd." and row2[13] == 10
    assert comp["C2"].hyperlink.target == "https://www.examplecapital.test" and comp["C2"].style == "Hyperlink"
    assert comp["K2"].hyperlink.target == "https://www.examplecapital.test/careers"
    assert comp["L2"].number_format == "yyyy-mm-dd"
    assert comp["E2"].alignment.wrap_text
    evil = next(r for r in comp.iter_rows(min_row=2) if r[1].value and r[1].value.startswith("=HYPERLINK"))
    assert evil[1].data_type == "s"  # formula-injection guard keeps it a string
    assert evil[2].hyperlink is None and evil[2].value == "javascript:alert(1)"
    assert "My notes: -cmd" in evil[14].value
    light = next(r for r in comp.iter_rows(min_row=2) if r[1].value == "Similar Co Partners")
    assert light[14].value.startswith("[Light research — full research pending] ")
    rules = comp.conditional_formatting
    assert any("N2:N" in str(r.sqref) for r in rules)

    people = wb["People and Contacts"]
    assert people.max_row == 4
    rahul = next(r for r in people.iter_rows(min_row=2) if r[1].value == "Rahul Shah")
    assert rahul[6].hyperlink.target == "mailto:rahul.shah@examplecapital.test"
    assert rahul[7].value == "+912240001234" and rahul[7].data_type == "s"
    assert rahul[8].value == "Verified" and rahul[12].value == "High (Top 2)" and rahul[13].value == "Contacted"
    assert rahul[16].hyperlink is not None and "Experience: Analyst, Big Bank" in rahul[9].value
    first = [c.value for c in people[2]]
    assert first[1] == "Priya Mehta"  # sorted by company priority, then recommended_rank
    priya_link = people["F2"]
    assert priya_link.hyperlink.target == "https://www.linkedin.com/in/priya-mehta-3b1a92"

    opps = wb["Internship Opportunities"]
    assert opps.max_row == 2  # shortlisted=false rows excluded by default
    assert opps["L2"].value == "Currently Open" and opps["C2"].value == "M&A"
    assert opps["J2"].number_format == "yyyy-mm-dd" and str(opps["J2"].value).startswith("2027-01-15")
    assert opps["K2"].hyperlink is not None
    assert "Preferred education: B.Com / BBA" in opps["F2"].value
    wb_all = _wb(client, include_unshortlisted="true")
    all_opps = wb_all["Internship Opportunities"]
    assert all_opps.max_row == 3
    marketing = next(r for r in all_opps.iter_rows(min_row=2) if r[1].value == "Marketing Intern")
    assert marketing[9].value == "Rolling" and marketing[12].value == 4

    out = wb["Email Outreach Tracker"]
    assert out.max_row == 2 and out["A2"].value == "Rahul Shah" and out["G2"].value == "Sent"
    assert out["D2"].hyperlink.target == "mailto:rahul.shah@examplecapital.test"
    assert out["L2"].value == "Send follow-up 1 (due 2026-11-25)"
    assert out["N2"].value == "2026-11-20 OUT Initial email: Hello\n2026-11-21 NOTE Note"

    hist = wb["Research History"]
    assert hist.max_row == 2
    assert hist["B2"].value == "Company name" and hist["I2"].value == "Completed"
    assert hist["C2"].number_format == "yyyy-mm-dd hh:mm" and hist["C2"].value.tzinfo is None
    assert "Example Capital Advisors Pvt. Ltd." in hist["D2"].value and "Rahul Shah (" in hist["E2"].value
    assert hist["H2"].value.startswith("• ")
    assert client.get("/api/automation/activity", params={"kind": "export_generated"}).json()["total"] == 2
