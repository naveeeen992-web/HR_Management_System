"""End-to-end integration tests for NuvamOS Modular Monolith Backend."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Point test suite to a clean isolated SQLite database before importing app.
TEST_DB = Path(__file__).parent / "test_nuvamos.db"
if TEST_DB.exists():
    TEST_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{TEST_DB.as_posix()}"

from app.core.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.main import create_app  # noqa: E402
from app.workers.tasks import (  # noqa: E402
    check_statutory_deadlines,
    generate_certificate_qr,
    render_gst_invoice_pdf,
    send_daily_executive_digest,
)


@pytest.fixture(scope="module")
def client():
    app = create_app()
    with TestClient(app) as c:
        yield c
    if TEST_DB.exists():
        try:
            TEST_DB.unlink()
        except PermissionError:
            pass


USER_PASSWORDS = {
    "founder@nuvam.in": "Founder#Nuvam26",
    "admin@nuvam.in": "Admin#Nuvam26",
    "ops@nuvam.in": "Ops#Nuvam26",
    "finance@nuvam.in": "Finance#Nuvam26",
    "lead@nuvam.in": "Lead#Nuvam26",
    "divya@nuvam.in": "Eng#Nuvam26",
    "aarav@nuvam.in": "Intern#Nuvam26",
    "ca.ravi@nuvam.in": "Audit#Nuvam26",
}


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": USER_PASSWORDS[email]},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_auth_me(client: TestClient):
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "healthy"

    # Wrong password rejected
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "founder@nuvam.in", "password": "WrongPassword123"},
    )
    assert bad.status_code == 401

    # Self-signup blocks Founder/Admin elevation
    elevate = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Evil User",
            "email": "evil@nuvam.in",
            "password": "Password123!",
            "role_name": "Founder",
        },
    )
    assert elevate.status_code == 403

    # Self-signup saves credentials in DB and allows separate login
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Priya Nair",
            "email": "priya.nair@nuvam.in",
            "password": "Priya#2026Pass",
            "role_name": "Finance",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["user"]["role_name"] == "Finance"

    relogin = client.post(
        "/api/v1/auth/login",
        json={"email": "priya.nair@nuvam.in", "password": "Priya#2026Pass"},
    )
    assert relogin.status_code == 200

    headers = _auth_headers(client, "founder@nuvam.in")
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["role_name"] == "Founder"
    assert me.json()["permissions"] == ["F"] * 10


def test_rbac_least_privilege_isolation(client: TestClient):
    intern_h = _auth_headers(client, "aarav@nuvam.in")
    eng_h = _auth_headers(client, "divya@nuvam.in")
    auditor_h = _auth_headers(client, "ca.ravi@nuvam.in")

    # Intern & Engineer cannot read Finance invoices, CRM deals, Compliance grants, or Admin users
    for headers in (intern_h, eng_h):
        assert client.get("/api/v1/finance/invoices", headers=headers).status_code == 403
        assert client.get("/api/v1/crm/deals", headers=headers).status_code == 403
        assert client.get("/api/v1/compliance/grants", headers=headers).status_code == 403
        assert client.get("/api/v1/admin/users", headers=headers).status_code == 403

    # Engineer can read projects & tasks
    assert client.get("/api/v1/projects/tasks", headers=eng_h).status_code == 200

    # Intern has Self access to internship roster (only sees self)
    roster = client.get("/api/v1/internships/roster", headers=intern_h)
    assert roster.status_code == 200
    assert len(roster.json()) == 1
    assert roster.json()[0]["full_name"] == "Aarav Menon"

    # Auditor can read audit logs and invoices, but cannot mutate Finance
    assert client.get("/api/v1/admin/audit-logs", headers=auditor_h).status_code == 200
    assert client.get("/api/v1/finance/invoices", headers=auditor_h).status_code == 200
    assert (
        client.post(
            "/api/v1/finance/invoices",
            headers=auditor_h,
            json={
                "invoice_number": "INV-AUD-BLOCK",
                "client_name": "Test",
                "items": [{"description": "Audit", "qty": 1, "rate": 1000}],
            },
        ).status_code
        == 403
    )


def test_gst_invoice_intra_and_inter_state_math(client: TestClient):
    founder_h = _auth_headers(client, "founder@nuvam.in")

    # Intra-state: 100,000 -> CGST 9,000 + SGST 9,000 = Total 118,000; TDS 10% = 10,000; Net = 108,000
    intra = client.post(
        "/api/v1/finance/invoices",
        headers=founder_h,
        json={
            "invoice_number": "INV-TEST-INTRA",
            "client_name": "COXBIT Technologies",
            "supply_type": "INTRA",
            "items": [{"description": "Backend API", "qty": 1, "rate": "100000.00"}],
        },
    )
    assert intra.status_code == 201, intra.text
    d1 = intra.json()
    assert float(d1["cgst"]) == 9000.00
    assert float(d1["sgst"]) == 9000.00
    assert float(d1["igst"]) == 0.00
    assert float(d1["total_amount"]) == 118000.00
    assert float(d1["tds_amount"]) == 10000.00
    assert float(d1["net_receivable"]) == 108000.00

    # Inter-state: 100,000 -> IGST 18,000 = Total 118,000
    inter = client.post(
        "/api/v1/finance/invoices",
        headers=founder_h,
        json={
            "invoice_number": "INV-TEST-INTER",
            "client_name": "Bangalore Client",
            "supply_type": "INTER",
            "items": [{"description": "AI Module", "qty": 2, "rate": "50000.00"}],
        },
    )
    assert inter.status_code == 201, inter.text
    d2 = inter.json()
    assert float(d2["cgst"]) == 0.00
    assert float(d2["sgst"]) == 0.00
    assert float(d2["igst"]) == 18000.00
    assert float(d2["total_amount"]) == 118000.00


def test_cross_module_deal_won_provisions_project_and_invoice(client: TestClient):
    founder_h = _auth_headers(client, "founder@nuvam.in")
    deals = client.get("/api/v1/crm/deals", headers=founder_h).json()
    target_deal = next(d for d in deals if d["stage"] != "Won")

    res = client.patch(
        f"/api/v1/crm/deals/{target_deal['id']}/stage",
        headers=founder_h,
        json={"stage": "Won", "lead_name": "Karthik R"},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert "project_id" in body["provisioned"]
    assert body["provisioned"]["invoice_number"].startswith("INV-AUTO-")

    # Verify audit log captured the transition
    logs = client.get("/api/v1/admin/audit-logs", headers=founder_h).json()
    assert any(l["action"] == "Deal stage transition" and l["entity_id"] == target_deal["id"] for l in logs)


def test_visiongate_webhook_qr_verify_and_mom_to_task(client: TestClient):
    founder_h = _auth_headers(client, "founder@nuvam.in")

    # VisionGate webhook requires valid secret
    bad_wh = client.post(
        "/api/v1/hrms/webhooks/visiongate",
        json={"user_id": "emp-karthik", "employee_name": "Karthik Raja", "checkin_time": "09:10"},
    )
    assert bad_wh.status_code == 401

    ok_wh = client.post(
        "/api/v1/hrms/webhooks/visiongate",
        headers={"x-visiongate-secret": "vg-dev-webhook-secret"},
        json={"user_id": "emp-karthik", "employee_name": "Karthik Raja", "checkin_time": "09:10"},
    )
    assert ok_wh.status_code == 201
    assert ok_wh.json()["status"] == "synced"

    # Public QR verification endpoint
    qr_res = client.get("/api/v1/verify/NV-CRT-2026-0098")
    assert qr_res.status_code == 200
    assert qr_res.json()["valid"] is True
    assert qr_res.json()["intern_name"] == "Aarav Menon"

    # Celery QR PNG generator task
    qr_task = generate_certificate_qr("NV-CRT-2026-0098")
    assert qr_task["png_bytes"] > 100

    # MoM action item -> Project Sprint Task
    moms = client.get("/api/v1/kb/mom", headers=founder_h).json()
    conv = client.post(f"/api/v1/kb/mom/{moms[0]['id']}/convert-task", headers=founder_h)
    assert conv.status_code == 201
    assert conv.json()["task_code"].startswith("NOS-")


def test_cockpit_and_unified_approvals(client: TestClient):
    founder_h = _auth_headers(client, "founder@nuvam.in")

    cockpit = client.get("/api/v1/dashboard/cockpit", headers=founder_h)
    assert cockpit.status_code == 200
    assert cockpit.json()["kpis"]["active_projects"] >= 4

    approvals = client.get("/api/v1/dashboard/approvals", headers=founder_h).json()
    assert len(approvals) >= 1

    first = approvals[0]
    dec = client.post(
        f"/api/v1/dashboard/approvals/{first['id']}/decision",
        headers=founder_h,
        json={"decision": "Approved"},
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "Approved"


def test_payroll_compliance_infra_and_rbac_update(client: TestClient):
    founder_h = _auth_headers(client, "founder@nuvam.in")

    # Monthly payroll + intern stipend run
    pay = client.post("/api/v1/finance/payroll/run?period_label=Dec%202026", headers=founder_h)
    assert pay.status_code == 201
    assert float(pay.json()["total_payout"]) > 0

    # Grants, IT & DevOps, and KB read checks
    assert len(client.get("/api/v1/compliance/grants", headers=founder_h).json()) >= 2
    assert len(client.get("/api/v1/infra/nodes", headers=founder_h).json()) >= 1
    assert len(client.get("/api/v1/kb/wiki?q=FastAPI", headers=founder_h).json()) >= 1

    # Live RBAC matrix cell update + audit trail
    upd = client.put(
        "/api/v1/admin/rbac",
        headers=founder_h,
        json={"role_name": "Engineer", "module_id": 6, "access_level": "R"},
    )
    assert upd.status_code == 200
    assert upd.json()["access_level"] == "R"

    # Engineer now gains Read access to CRM deals
    eng_h = _auth_headers(client, "divya@nuvam.in")
    assert client.get("/api/v1/crm/deals", headers=eng_h).status_code == 200

    # Restore Engineer CRM permission back to N
    rest = client.put(
        "/api/v1/admin/rbac",
        headers=founder_h,
        json={"role_name": "Engineer", "module_id": 6, "access_level": "N"},
    )
    assert rest.status_code == 200

    # Finance payroll list & P&L, Client Portal, Project creation + time log burn update
    assert len(client.get("/api/v1/finance/payroll", headers=founder_h).json()["payslips"]) > 0
    assert "net_operating_delta" in client.get("/api/v1/finance/pnl", headers=founder_h).json()
    portal = client.get("/api/v1/crm/client-portal/COXBIT%20Technologies")
    assert portal.status_code == 200
    assert len(portal.json()["projects"]) >= 1

    new_proj = client.post(
        "/api/v1/projects",
        headers=founder_h,
        json={"name": "Edge SDK", "project_type": "INTERNAL_PRODUCT", "quoted_hours": "100.00"},
    )
    assert new_proj.status_code == 201
    proj_id = new_proj.json()["id"]
    tl = client.post(
        "/api/v1/projects/time-logs",
        headers=founder_h,
        json={"task_code": "NOS-142", "project_id": proj_id, "hours": "8.00"},
    )
    assert tl.status_code == 201
    projs = client.get("/api/v1/projects", headers=founder_h).json()
    edge_proj = next(p for p in projs if p["id"] == proj_id)
    assert edge_proj["budget_burn_pct"] == 8

    # Invalid role rejected with 400; logout clears cookie
    bad_user = client.post(
        "/api/v1/admin/users",
        headers=founder_h,
        json={"email": "x@nuvam.in", "full_name": "X", "password": "Password123", "role_name": "InvalidRole"},
    )
    assert bad_user.status_code == 400
    assert client.post("/api/v1/auth/logout").status_code == 200


def test_full_architecture_workflows(client: TestClient):
    founder_h = _auth_headers(client, "founder@nuvam.in")

    # 1. Finance CA Export Pack (GSTR-1 + Tally XML) & Grant UC
    gst_pack = client.get("/api/v1/finance/gst/export", headers=founder_h)
    assert gst_pack.status_code == 200
    assert "gstr1" in gst_pack.json()
    assert "TALLYREQUEST" in gst_pack.json()["tally_xml_preview"]

    uc = client.get("/api/v1/finance/grants/uc", headers=founder_h)
    assert uc.status_code == 200
    assert len(uc.json()["heads"]) >= 2

    # 2. Internship ATS -> Convert to Active Intern + Issue QR Certificate
    app_res = client.post(
        "/api/v1/internships/applicants",
        headers=founder_h,
        json={"full_name": "Kiran K", "college_track": "PSG · AI/CV"},
    )
    assert app_res.status_code == 201
    conv = client.post(
        f"/api/v1/internships/applicants/{app_res.json()['id']}/convert",
        headers=founder_h,
        json={"track": "AI/CV", "monthly_stipend": "10000.00"},
    )
    assert conv.status_code == 201
    assert conv.json()["user_email"].endswith("@intern.nuvam.in")

    certs = client.get("/api/v1/internships/certificates", headers=founder_h).json()
    queued = next(c for c in certs if c["status"] == "Queued")
    issued = client.post(f"/api/v1/internships/certificates/{queued['id']}/issue", headers=founder_h)
    assert issued.status_code == 200
    assert issued.json()["certificate"]["status"] == "Issued"

    # 3. HRMS Offboarding blocked by Laptop -> IT Return unblocks Exit!
    blocked = client.get("/api/v1/hrms/offboarding/Rohit%20P", headers=founder_h)
    assert blocked.status_code == 200
    assert blocked.json()["cleared"] is False
    asset_id = blocked.json()["pending_assets"][0]["id"]

    ret = client.post(f"/api/v1/infra/hardware/{asset_id}/return", headers=founder_h)
    assert ret.status_code == 200
    assert ret.json()["status"] == "Returned"

    cleared = client.get("/api/v1/hrms/offboarding/Rohit%20P", headers=founder_h)
    assert cleared.status_code == 200
    assert cleared.json()["cleared"] is True

    # 4. Legal Vault pre-signed URL + Compliance filing update + Client Portal UAT signoff
    vault = client.get("/api/v1/compliance/vault", headers=founder_h).json()
    url_res = client.get(f"/api/v1/compliance/vault/{vault[0]['id']}/presigned-url", headers=founder_h)
    assert url_res.status_code == 200
    assert url_res.json()["expires_in_seconds"] == 900

    uat = client.post("/api/v1/crm/client-portal/COXBIT%20Technologies/uat-signoff?build_version=3.2")
    assert uat.status_code == 200
    assert uat.json()["signed_off"] is True

    # 5. Admin automation rule dry-run & backup trigger
    rules = client.get("/api/v1/admin/rules", headers=founder_h).json()
    dry = client.post(f"/api/v1/admin/rules/{rules[0]['id']}/test", headers=founder_h)
    assert dry.status_code == 200
    assert dry.json()["match_count"] >= 2

    bak = client.post("/api/v1/admin/backups/trigger", headers=founder_h)
    assert bak.status_code == 200
    assert bak.json()["status"] == "completed"

    # 6. DB-backed workspace endpoint respects RBAC & PeopleSync naming
    ws_founder = client.get("/api/v1/dashboard/workspace", headers=founder_h).json()
    assert len(ws_founder["tables"]["invoices-ledger"]) >= 5
    assert len(ws_founder["wikiPages"]) >= 4
    assert "Nithinprabu" not in str(ws_founder)

    intern_h = _auth_headers(client, "aarav@nuvam.in")
    ws_intern = client.get("/api/v1/dashboard/workspace", headers=intern_h).json()
    assert "invoices-ledger" not in ws_intern["tables"]
    assert "audit-stream" not in ws_intern["tables"]
    assert "intern-roster" in ws_intern["tables"]


def test_module1_filters_financials_heatmap_escalations_and_workers(client: TestClient):
    founder_h = _auth_headers(client, "founder@nuvam.in")
    auditor_h = _auth_headers(client, "ca.ravi@nuvam.in")

    # 1. Date-range filtering (MTD vs QTD vs YTD) and live Financial Health metrics
    ws_mtd = client.get("/api/v1/dashboard/workspace?range=MTD", headers=founder_h).json()
    ws_qtd = client.get("/api/v1/dashboard/workspace?range=QTD", headers=founder_h).json()
    ws_ytd = client.get("/api/v1/dashboard/workspace?range=YTD", headers=founder_h).json()

    assert ws_mtd["dateRange"] == "MTD"
    assert ws_qtd["dateRange"] == "QTD"
    assert ws_ytd["dateRange"] == "YTD"
    assert ws_mtd["charts"]["rev-burn-area"]["labels"] == ["Wk 1", "Wk 2", "Wk 3", "Wk 4"]
    assert len(ws_qtd["charts"]["rev-burn-area"]["labels"]) == 3
    assert ws_mtd["charts"]["runway-gauge"]["value"] > 0
    assert sum(x["value"] for x in ws_mtd["charts"]["cash-split-donut"]) == 100
    assert len(ws_mtd["charts"]["aging-bar"]["series"][0]) == 3

    cockpit_qtd = client.get("/api/v1/dashboard/cockpit?range=QTD", headers=founder_h)
    assert cockpit_qtd.status_code == 200
    assert cockpit_qtd.json()["range"] == "QTD"
    assert cockpit_qtd.json()["kpis"]["runway_months"] > 0

    # 2. Structured 14-day utilization heatmap from projects.time_logs
    hm = ws_mtd["charts"]["util-heatmap"]
    assert isinstance(hm, dict)
    assert len(hm["days"]) == 14
    assert len(hm["rows"]) >= 2
    assert len(hm["values"]) == len(hm["rows"])
    assert all(len(r) == 14 for r in hm["values"])

    # 3. Unified approvals includes Quotation & PayrollRun + persisted comments
    approvals = client.get("/api/v1/dashboard/approvals", headers=founder_h).json()
    kinds = {a["kind"] for a in approvals}
    assert "Quotation sign-off" in kinds
    assert "Payroll & stipends" in kinds

    quote_item = next(a for a in approvals if a["kind"] == "Quotation sign-off")
    assert (
        client.post(
            f"/api/v1/dashboard/approvals/{quote_item['id']}/comments",
            headers=auditor_h,
            json={"comment": "Should be blocked"},
        ).status_code
        == 403
    )

    comment_res = client.post(
        f"/api/v1/dashboard/approvals/{quote_item['id']}/comments",
        headers=founder_h,
        json={"comment": "Margin verified against Q3 rate card"},
    )
    assert comment_res.status_code == 201, comment_res.text
    assert comment_res.json()["comment"] == "Margin verified against Q3 rate card"

    ws_after_comment = client.get("/api/v1/dashboard/workspace", headers=founder_h).json()
    details = ws_after_comment["approvalDetails"][quote_item["id"]]
    assert any(c["comment"] == "Margin verified against Q3 rate card" for c in details["comments"])

    dec_quote = client.post(
        f"/api/v1/dashboard/approvals/{quote_item['id']}/decision",
        headers=founder_h,
        json={"decision": "Approved"},
    )
    assert dec_quote.status_code == 200
    assert dec_quote.json()["status"] == "Approved"

    # 4. 1-click Escalation from Delivery Pulse updates Project health, Sprint board, and alerts
    assert (
        client.post(
            "/api/v1/dashboard/escalations",
            headers=auditor_h,
            json={
                "entity_type": "milestone",
                "entity_title": "M2 Core API",
                "project_name": "COXBIT Portal",
                "note": "Read-only auditor cannot escalate",
                "severity": "Red",
            },
        ).status_code
        == 403
    )

    esc_res = client.post(
        "/api/v1/dashboard/escalations",
        headers=founder_h,
        json={
            "entity_type": "milestone",
            "entity_title": "M2 Core API",
            "project_name": "COXBIT Portal",
            "note": "Client UAT dependency slipping beyond Dec 20",
            "severity": "Red",
        },
    )
    assert esc_res.status_code == 201, esc_res.text
    assert esc_res.json()["task_code"].startswith("ESC-")
    assert esc_res.json()["project_health"] == "Red"

    ws_after_esc = client.get("/api/v1/dashboard/workspace", headers=founder_h).json()
    assert any("COXBIT Portal" in n["title"] for n in ws_after_esc["notifications"])
    coxbit_row = next(r for r in ws_after_esc["tables"]["delivery-rag"] if r[0] == "COXBIT Portal")
    assert coxbit_row[4] == "Red"

    # 5. Statutory deadline sweep & 9:00 AM IST daily executive digest
    sweep_res = client.post("/api/v1/dashboard/statutory/sweep", headers=founder_h)
    assert sweep_res.status_code == 200, sweep_res.text
    assert sweep_res.json()["alerts_queued"] >= 1

    # Direct Celery task invocations deduplicate & log to audit.webhook_deliveries
    worker_sweep = check_statutory_deadlines()
    assert worker_sweep["status"] == "checked"
    assert worker_sweep["alerts_queued"] == 0

    digest_res = client.post("/api/v1/dashboard/digest/run", headers=founder_h)
    assert digest_res.status_code == 200, digest_res.text
    assert "PeopleSync Daily Executive Digest" in digest_res.json()["summary"]

    worker_digest = send_daily_executive_digest()
    assert "PeopleSync Daily Executive Digest" in worker_digest["summary"]
    ws_final = client.get("/api/v1/dashboard/workspace", headers=founder_h).json()
    assert any(c["title"] == "executive-digest" for c in ws_final["cards"]["webhooks-cards"])


def test_module2_accounting_payments_recon_payroll_grants_and_pnl(client: TestClient):
    founder_h = _auth_headers(client, "founder@nuvam.in")
    fin_h = _auth_headers(client, "finance@nuvam.in")

    # 1. Invalid GSTIN rejected (422)
    bad_inv = client.post(
        "/api/v1/finance/invoices",
        headers=fin_h,
        json={
            "invoice_number": "INV-BAD-GSTIN",
            "client_name": "Bad Client",
            "client_gstin": "BADGST123",
            "items": [{"description": "Dev", "qty": 1, "rate": 1000}],
        },
    )
    assert bad_inv.status_code == 422

    # Create valid GST invoice and test partial -> full payments + Credit Note + HTML document + Celery task
    inv_res = client.post(
        "/api/v1/finance/invoices",
        headers=fin_h,
        json={
            "invoice_number": "INV-M2-PAY",
            "client_name": "COXBIT Technologies",
            "client_gstin": "33AAFCC1234K1Z2",
            "supply_type": "INTRA",
            "items": [{"description": "Sprint Module", "sac_code": "998314", "qty": 1, "rate": 100000}],
        },
    )
    assert inv_res.status_code == 201, inv_res.text
    inv_id = inv_res.json()["id"]  # total_amount = 118,000.00

    p1 = client.post(
        f"/api/v1/finance/invoices/{inv_id}/payments",
        headers=fin_h,
        json={"amount": 50000, "payment_mode": "UPI", "utr_reference": "UPI-M2-001"},
    )
    assert p1.status_code == 201, p1.text
    assert p1.json()["invoice_status"] == "Partial"

    cn = client.post(
        f"/api/v1/finance/invoices/{inv_id}/credit-notes",
        headers=fin_h,
        json={"reason": "Minor scope trim", "subtotal": 10000},
    )
    assert cn.status_code == 201, cn.text  # reduces remaining balance by 11,800

    p2 = client.post(
        f"/api/v1/finance/invoices/{inv_id}/payments",
        headers=fin_h,
        json={"amount": 56200, "payment_mode": "NEFT", "utr_reference": "NEFT-M2-002"},
    )
    assert p2.status_code == 201, p2.text
    assert p2.json()["invoice_status"] == "Paid"

    doc_html = client.get(f"/api/v1/finance/invoices/{inv_id}/document", headers=fin_h)
    assert doc_html.status_code == 200
    assert "INV-M2-PAY" in doc_html.text

    pdf_meta = render_gst_invoice_pdf("INV-M2-PAY")
    assert pdf_meta["html_bytes"] > 200

    rem = client.post("/api/v1/finance/invoices/overdue-reminders", headers=fin_h)
    assert rem.status_code == 200
    assert rem.json()["reminded_count"] >= 1

    # 2. Bank statement CSV import + auto-match & manual match
    csv_res = client.post(
        "/api/v1/finance/reconciliation/import",
        headers=fin_h,
        json={
            "csv_text": "date,narration,utr,amount,direction\nDec 10,NEFT INV-2026-0141,UTR112233,672000,INFLOW\nDec 10,Unknown POS Debit,POS999,1250,OUTFLOW"
        },
    )
    assert csv_res.status_code == 201, csv_res.text
    assert csv_res.json()["imported"] == 2
    assert csv_res.json()["matched"] == 1
    unmatched_line = next(l for l in csv_res.json()["lines"] if l["status"] == "Pending")

    match_res = client.post(
        f"/api/v1/finance/reconciliation/{unmatched_line['id']}/match",
        headers=fin_h,
        json={"matched_reference": "EXP-POS-01"},
    )
    assert match_res.status_code == 200
    assert match_res.json()["status"] == "Matched"

    # 3. Vendor Bill with GSTIN & Input GST -> Approval posts GL & queues NEFT + updates GST export ITC
    exp_res = client.post(
        "/api/v1/finance/expenses",
        headers=fin_h,
        json={
            "category": "Cloud & hosting",
            "cost_center": "VisionGate",
            "amount": 50000,
            "expense_type": "VENDOR_BILL",
            "vendor_gstin": "33AABCU9603R1ZM",
            "input_gst_amount": 9000,
            "has_tax_invoice": True,
        },
    )
    assert exp_res.status_code == 201, exp_res.text
    exp_id = exp_res.json()["id"]

    dec_exp = client.post(
        f"/api/v1/finance/expenses/{exp_id}/decision?decision=Approved",
        headers=founder_h,
    )
    assert dec_exp.status_code == 200, dec_exp.text
    assert dec_exp.json()["payout_status"] == "NEFT_Queued"

    gst_export = client.get("/api/v1/finance/gst/export", headers=fin_h).json()
    assert float(gst_export["itc"]["total_itc"]) >= 9000.0
    assert "VB-078" in gst_export["itc"]["missing_tax_invoices"]

    # 4. HRMS-linked Payroll Run (PF/PT/TDS) & Payslip HTML document
    pr_res = client.post("/api/v1/finance/payroll/run?period_label=Jan%202027", headers=founder_h)
    assert pr_res.status_code == 201, pr_res.text
    payroll_data = client.get("/api/v1/finance/payroll", headers=fin_h).json()
    staff_slip = next(
        p for p in payroll_data["payslips"] if p["payroll_run_id"] == pr_res.json()["id"] and p["recipient_type"] == "Staff"
    )
    assert float(staff_slip["pf_deduction"]) == 1800.0
    assert float(staff_slip["pt_deduction"]) == 200.0
    assert float(staff_slip["tds_deduction"]) > 0

    slip_doc = client.get(f"/api/v1/finance/payroll/{staff_slip['id']}/document", headers=fin_h)
    assert slip_doc.status_code == 200
    assert "Salary Payslip" in slip_doc.text

    # 5. Grant Cap Enforcement & CSV SoE/UC Export
    ledgers = client.get("/api/v1/finance/grant-ledgers", headers=fin_h).json()
    consumables = next(l for l in ledgers if l["budget_head"] == "Consumables")
    over_cap = client.post(
        f"/api/v1/finance/grants/{consumables['id']}/spend",
        headers=fin_h,
        json={"amount": 900000, "description": "Exceeds 5L cap"},
    )
    assert over_cap.status_code == 400

    ok_spend = client.post(
        f"/api/v1/finance/grants/{consumables['id']}/spend",
        headers=fin_h,
        json={"amount": 50000, "description": "Edge hardware kit"},
    )
    assert ok_spend.status_code == 200, ok_spend.text

    uc_csv = client.get("/api/v1/finance/grants/uc?format=csv", headers=fin_h)
    assert uc_csv.status_code == 200
    assert "Grant Name,Budget Head" in uc_csv.text

    # 6. Project-wise P&L & Balance Sheet + live Module 2 workspace blocks
    pnl = client.get("/api/v1/finance/pnl", headers=fin_h).json()
    assert "direct_hours_cost" in pnl and len(pnl["projects"]) >= 4

    bs = client.get("/api/v1/finance/balance-sheet", headers=fin_h).json()
    assert float(bs["assets"]["total_assets"]) > 0
    assert "net_equity" in bs

    ws = client.get("/api/v1/dashboard/workspace", headers=founder_h).json()
    assert len(ws["invoiceIds"]) >= 6
    assert len(ws["payslipIds"]) >= 2
    assert len(ws["tables"]["bank-recon"]) >= 3
    assert len(ws["charts"]["spend-donut"]) >= 1


def test_module3_delivery_rice_burn_alerts_bugs_and_release_kb(client: TestClient):
    founder_h = _auth_headers(client, "founder@nuvam.in")

    # 1. Task PR link update + persisted comments
    upd = client.patch(
        "/api/v1/projects/tasks/NOS-142",
        headers=founder_h,
        json={"pr_url": "https://github.com/nuvam/peoplesync/pull/142", "priority": "Critical"},
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["pr_url"] == "https://github.com/nuvam/peoplesync/pull/142"

    cmt = client.post(
        "/api/v1/projects/tasks/NOS-142/comments",
        headers=founder_h,
        json={"body": "Webhook exponential retry verified cleanly."},
    )
    assert cmt.status_code == 201, cmt.text

    # 2. Milestone UAT sign-off triggers Draft Invoice + CR approval expands quoted_hours
    milestones = client.get("/api/v1/projects/milestones", headers=founder_h).json()
    pending_ms = next(m for m in milestones if m["status"] != "Done")
    ms_sign = client.post(f"/api/v1/projects/milestones/{pending_ms['id']}/signoff", headers=founder_h)
    assert ms_sign.status_code == 200, ms_sign.text
    assert ms_sign.json()["triggered_invoice"].startswith("INV-MS-")

    crs = client.get("/api/v1/projects/change-requests", headers=founder_h).json()
    pending_cr = next(c for c in crs if c["status"] == "Pending")
    cr_dec = client.post(
        f"/api/v1/projects/change-requests/{pending_cr['id']}/decision",
        headers=founder_h,
        json={"decision": "Approved"},
    )
    assert cr_dec.status_code == 200, cr_dec.text
    assert cr_dec.json()["status"] == "Approved"

    # 3. >80% hour burn alert on TimeLog
    burn_proj = client.post(
        "/api/v1/projects",
        headers=founder_h,
        json={"name": "Burn Alert SOW", "project_type": "CLIENT", "quoted_hours": "10.00"},
    )
    assert burn_proj.status_code == 201
    bp_id = burn_proj.json()["id"]

    tl = client.post(
        "/api/v1/projects/time-logs",
        headers=founder_h,
        json={"task_code": "NOS-142", "project_id": bp_id, "hours": "8.50", "billable": True},
    )
    assert tl.status_code == 201, tl.text
    assert tl.json()["burn_alert"] is True

    # 4. RICE scoring backlog item
    rice = client.post(
        "/api/v1/projects/rice",
        headers=founder_h,
        json={"feature_name": "Face Liveness INT8", "reach": 500, "impact": "3.0", "confidence": 80, "effort": "10.0"},
    )
    assert rice.status_code == 201, rice.text
    assert rice.json()["rice_score"] == 120

    # 5. QA Bug create & status update
    bug = client.post(
        "/api/v1/projects/bugs",
        headers=founder_h,
        json={"title": "Mobile timer pause sync", "project_name": "PeopleSync Attend", "severity": "High", "owner_name": "Divya S"},
    )
    assert bug.status_code == 201, bug.text
    bug_upd = client.patch(
        f"/api/v1/projects/bugs/{bug.json()['id']}",
        headers=founder_h,
        json={"status": "Done"},
    )
    assert bug_upd.status_code == 200
    assert bug_upd.json()["status"] == "Done"

    # 6. Release UAT sign-off updates KB Changelog Wiki
    releases = client.get("/api/v1/projects/releases", headers=founder_h).json()
    staging_rel = next(r for r in releases if r["status"] != "Live")
    rel_sign = client.post(
        f"/api/v1/projects/releases/{staging_rel['id']}/signoff",
        headers=founder_h,
        json={"changelog_notes": "UAT verified for SSO & GST PDF exports."},
    )
    assert rel_sign.status_code == 200, rel_sign.text
    assert rel_sign.json()["kb_synced"] is True
    wiki_hits = client.get("/api/v1/kb/wiki?q=Changelog", headers=founder_h).json()
    assert len(wiki_hits) >= 1

    # 7. Live workspace hydration for Module 3 blocks
    ws = client.get("/api/v1/dashboard/workspace", headers=founder_h).json()
    assert ws["taskDetails"]["NOS-142"]["pr_url"] == "https://github.com/nuvam/peoplesync/pull/142"
    assert len(ws["taskDetails"]["NOS-142"]["comments"]) >= 1
    assert len(ws["tables"]["rice-backlog"]) >= 4
    assert len(ws["tables"]["weekly-timesheet"]) >= 1
    assert sum(item["percent"] for item in ws["progress"]["billable-split"]) == 100
    assert len(ws["milestoneIds"]) >= 2
    assert len(ws["bugIds"]) >= 4
    assert len(ws["releaseIds"]) >= 2
    assert len(ws["projectOptions"]) >= 5
