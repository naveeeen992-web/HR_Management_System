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
os.environ["AUTH_RATE_LIMIT_LOGIN"] = "120/minute"

from app.core.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.main import create_app  # noqa: E402
from app.workers.tasks import (  # noqa: E402
    check_crm_alerts,
    check_internship_alerts,
    check_statutory_deadlines,
    generate_certificate_qr,
    lock_monthly_attendance,
    ping_uptime_endpoints,
    render_gst_invoice_pdf,
    run_encrypted_backup,
    send_daily_executive_digest,
    sweep_infra_secrets_and_nodes,
    sync_cloud_costs,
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


def test_module4_scorecards_onboarding_gate_reviews_pdfs_and_alerts(client: TestClient):
    founder_h = _auth_headers(client, "founder@nuvam.in")

    # 1. Interview scorecard submission & listing
    applicants = client.get("/api/v1/internships/applicants", headers=founder_h).json()
    cand = next(a for a in applicants if a["stage"] != "Joined")

    sc = client.post(
        f"/api/v1/internships/applicants/{cand['id']}/scorecards",
        headers=founder_h,
        json={
            "technical_score": 5,
            "problem_solving_score": 4,
            "communication_score": 5,
            "recommendation": "Strong Hire",
            "notes": "Clean Python architecture & SQL knowledge.",
        },
    )
    assert sc.status_code == 201, sc.text
    sc_list = client.get(f"/api/v1/internships/applicants/{cand['id']}/scorecards", headers=founder_h)
    assert sc_list.status_code == 200 and len(sc_list.json()) >= 1

    # 2. Onboarding gate blocks activation without GitHub/NOC/E-Sign -> passes once uploaded & e-signed
    conv = client.post(
        f"/api/v1/internships/applicants/{cand['id']}/convert",
        headers=founder_h,
        json={"track": "Full-Stack", "monthly_stipend": "9000.00"},
    )
    assert conv.status_code == 201, conv.text
    intern_id = conv.json()["intern"]["id"]
    assert conv.json()["intern"]["status"] == "Pending Docs"

    blocked_act = client.post(f"/api/v1/internships/roster/{intern_id}/activate", headers=founder_h)
    assert blocked_act.status_code == 400
    assert "GitHub handle required" in blocked_act.json()["detail"]

    onb = client.post(
        f"/api/v1/internships/roster/{intern_id}/onboarding",
        headers=founder_h,
        json={"github_handle": "@cand-dev", "noc_uploaded": True},
    )
    assert onb.status_code == 200

    es = client.post(
        f"/api/v1/internships/roster/{intern_id}/esign",
        headers=founder_h,
        json={"offer_letter_signed": True, "nda_signed": True},
    )
    assert es.status_code == 200

    offer_pdf = client.get(f"/api/v1/internships/roster/{intern_id}/offer-nda-pdf", headers=founder_h)
    assert offer_pdf.status_code == 200
    assert offer_pdf.headers["content-type"] == "application/pdf"
    assert offer_pdf.content.startswith(b"%PDF-1.4")

    ok_act = client.post(f"/api/v1/internships/roster/{intern_id}/activate", headers=founder_h)
    assert ok_act.status_code == 200, ok_act.text
    assert ok_act.json()["status"] == "Active"

    # 3. POST mentor review & Performance Report PDF export
    rev = client.post(
        "/api/v1/internships/reviews",
        headers=founder_h,
        json={
            "intern_name": conv.json()["intern"]["full_name"],
            "code_quality": 5,
            "punctuality": 5,
            "problem_solving": 4,
            "ownership": 4,
            "notes": "Shipped PR cleanly with unit tests.",
        },
    )
    assert rev.status_code == 201, rev.text
    assert rev.json()["ppo_score_pct"] == 90
    assert rev.json()["eligibility"] == "PPO Ready"

    perf_pdf = client.get(f"/api/v1/internships/roster/{intern_id}/performance-report", headers=founder_h)
    assert perf_pdf.status_code == 200
    assert perf_pdf.headers["content-type"] == "application/pdf"
    assert perf_pdf.content.startswith(b"%PDF-1.4")

    # 4. Celery Beat standup (>2 missed) & 14-day pre-completion alert sweep
    sweep = client.post("/api/v1/internships/alerts/sweep", headers=founder_h)
    assert sweep.status_code == 200, sweep.text
    assert sweep.json()["missed_standup_alerts"] >= 1
    assert sweep.json()["pre_completion_alerts"] >= 1

    worker_res = check_internship_alerts()
    assert worker_res["status"] == "checked"
    assert worker_res["alerts_queued"] == 0

    # 5. Public verify 404 check & live Module 4 workspace radar + drawer details
    assert client.get("/api/v1/verify/DOES-NOT-EXIST").status_code == 404
    ws = client.get("/api/v1/dashboard/workspace", headers=founder_h).json()
    assert len(ws["charts"]["rubric-bar"]["axes"]) == 4
    assert len(ws["charts"]["rubric-bar"]["series"]) >= 2
    assert cand["id"] in ws["scorecardsByApplicant"]
    assert intern_id in ws["internDetails"]


def test_module5_hrms_kyc_bssid_overlap_lock_policy_gate_and_exit_pdf(client: TestClient):
    """Module 5: leave_types/holidays, encrypted masked KYC, VisionGate BSSID + regularization,
    >30% leave overlap warning, 28th attendance lock -> payslip LOP, NDA/IP policy gate,
    OKR sliders, Appraisals, and Relieving Letter PDF asset gate."""
    founder_h = _auth_headers(client, "founder@nuvam.in")
    eng_h = _auth_headers(client, "divya@nuvam.in")

    # 1. Leave types & Tamil Nadu public holidays
    ltypes = client.get("/api/v1/hrms/leave-types", headers=founder_h)
    assert ltypes.status_code == 200
    assert any(t["code"] == "CL" for t in ltypes.json())

    hols = client.get("/api/v1/hrms/holidays", headers=founder_h)
    assert hols.status_code == 200
    assert any("Pongal" in h["name"] for h in hols.json())

    # 2. Employee 360 KYC encryption & masked response
    directory = client.get("/api/v1/hrms/directory", headers=founder_h)
    assert directory.status_code == 200
    divya = next(e for e in directory.json() if e["full_name"] == "Divya S")
    kyc_res = client.patch(
        f"/api/v1/hrms/directory/{divya['id']}/kyc",
        headers=eng_h,
        json={
            "pan_number": "ABCDE1234F",
            "aadhaar_number": "987654321098",
            "bank_account_number": "5010099887766",
            "ifsc_code": "HDFC0001234",
            "phone": "+91 98400 11223",
        },
    )
    assert kyc_res.status_code == 200, kyc_res.text
    kyc_json = kyc_res.json()
    assert kyc_json["has_kyc_vault"] is True
    assert kyc_json["pan_masked"] == "AB******4F"
    assert kyc_json["aadhaar_masked"] == "XXXX-XXXX-1098"
    assert kyc_json["bank_account_masked"].endswith("7766")
    assert "ABCDE1234F" not in str(kyc_json)

    # 3. VisionGate Wi-Fi BSSID verification + late/missed punch regularization
    bad_vg = client.post(
        "/api/v1/hrms/webhooks/visiongate",
        headers={"x-visiongate-secret": "vg-dev-webhook-secret"},
        json={
            "user_id": divya["user_id"] or divya["id"],
            "employee_name": "Divya S",
            "checkin_time": "09:10",
            "source": "VISIONGATE",
            "wifi_bssid": "de:ad:be:ef:00:99",
        },
    )
    assert bad_vg.status_code == 403

    ok_vg = client.post(
        "/api/v1/hrms/webhooks/visiongate",
        headers={"x-visiongate-secret": "vg-dev-webhook-secret"},
        json={
            "user_id": divya["user_id"] or divya["id"],
            "employee_name": "Divya S",
            "checkin_time": "09:05",
            "source": "VISIONGATE",
            "wifi_bssid": "aa:bb:cc:dd:ee:01",
        },
    )
    assert ok_vg.status_code == 201, ok_vg.text
    assert ok_vg.json()["bssid_verified"] is True

    reg = client.post(
        "/api/v1/hrms/regularizations",
        headers=eng_h,
        json={"work_date": "2026-12-10", "requested_time": "09:00", "reason": "Metro delay at Guindy"},
    )
    assert reg.status_code == 201, reg.text
    dec_reg = client.post(
        f"/api/v1/hrms/regularizations/{reg.json()['id']}/decision",
        headers=founder_h,
        json={"decision": "Approved"},
    )
    assert dec_reg.status_code == 200
    assert dec_reg.json()["status"] == "Approved"

    # 4. >30% concurrent team leave overlap warning (Vignesh R is already off Dec 12–14 in Core Engineering)
    lv = client.post(
        "/api/v1/hrms/leaves",
        headers=eng_h,
        json={"leave_type": "CL", "days": 2, "date_label": "Dec 12–13", "project_team": "Core Engineering"},
    )
    assert lv.status_code == 201, lv.text
    assert lv.json()["overlap_warning"] is True
    assert lv.json()["overlap_pct"] > 30

    # 5. 28th-of-month attendance lock feeding LOP days into finance.payslips
    lock_res = client.post("/api/v1/hrms/attendance/lock?period_label=Dec%202026", headers=founder_h)
    assert lock_res.status_code == 200, lock_res.text
    assert lock_res.json()["status"] == "locked"
    assert "lop_summary" in lock_res.json()

    worker_lock = lock_monthly_attendance("Dec 2026")
    assert worker_lock["status"] == "locked"

    # 6. NDA & IP PolicyAcknowledgment gate for newly registered user
    reg_user = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "New Policy Hire",
            "email": "policy.hire@nuvam.in",
            "password": "PolicyHire#2026",
            "role_name": "Engineer",
        },
    )
    assert reg_user.status_code == 201, reg_user.text
    new_h = {"Authorization": f"Bearer {reg_user.json()['access_token']}"}
    blocked = client.get("/api/v1/hrms/leaves", headers=new_h)
    assert blocked.status_code == 403
    assert "NDA" in blocked.json()["detail"]

    ack = client.post(
        "/api/v1/hrms/policies/acknowledge",
        headers=new_h,
        json={"policy_name": "NDA & IP Assignment", "typed_signature": "New Policy Hire"},
    )
    assert ack.status_code == 200, ack.text
    assert client.get("/api/v1/hrms/leaves", headers=new_h).status_code == 200

    # 7. OKR key-result sliders & Appraisal split-pane review
    okrs = client.get("/api/v1/hrms/okrs", headers=founder_h).json()
    assert len(okrs) >= 1
    okr_patch = client.patch(
        f"/api/v1/hrms/okrs/{okrs[0]['id']}",
        headers=founder_h,
        json={"key_results": [{"title": "Pilot deployment", "progress_pct": 85}, {"title": "SOC2 prep", "progress_pct": 95}]},
    )
    assert okr_patch.status_code == 200
    assert okr_patch.json()["progress_pct"] == 90

    appr = client.post(
        "/api/v1/hrms/appraisals",
        headers=founder_h,
        json={
            "employee_name": "Divya S",
            "period_label": "H2 2026",
            "self_rating": 4.5,
            "self_notes": "Delivered VisionGate backend",
            "manager_rating": 4.8,
            "manager_notes": "Strong ownership",
            "increment_pct": 14,
        },
    )
    assert appr.status_code == 201
    assert appr.json()["status"] == "Finalized"

    # 8. Relieving Letter PDF blocked when hardware asset Active (Vignesh R), succeeds when no pending hardware (Divya S)
    blocked_pdf = client.get("/api/v1/hrms/offboarding/Vignesh%20R/relieving-letter", headers=founder_h)
    assert blocked_pdf.status_code == 400
    ok_pdf = client.get("/api/v1/hrms/offboarding/Divya%20S/relieving-letter", headers=founder_h)
    assert ok_pdf.status_code == 200
    assert ok_pdf.headers["content-type"] == "application/pdf"
    assert ok_pdf.content.startswith(b"%PDF-1.4")

    # 9. Workspace payload includes Module 5 live structures
    ws = client.get("/api/v1/dashboard/workspace", headers=founder_h).json()
    assert len(ws["employeeDetails"]) >= 1
    assert len(ws["okrDetails"]) >= 1
    assert len(ws["appraisalIds"]) >= 1
    assert any(a["employee_name"] == "Divya S" for a in ws["appraisalDetails"].values())
    assert ws["policiesPending"] == []


def test_module6_crm_contacts_csv_quotes_pdf_alerts_followup_and_portal(client: TestClient):
    """Module 6: contacts & quotation_items, bulk CSV lead import, deal probability + stale-deal (>5d)
    & 30-day AMC renewal Celery alerts, versioned Quotation PDF export, Interaction Follow-Up Task,
    and signed magic-link /api/v1/portal/{token} + UAT signoff + invoice IDOR guard."""
    founder_h = _auth_headers(client, "founder@nuvam.in")
    ops_h = _auth_headers(client, "ops@nuvam.in")

    # 1. Client 360 & Contacts management
    accts = client.get("/api/v1/crm/accounts", headers=founder_h).json()
    coxbit = next(a for a in accts if "COXBIT" in a["name"])
    acct_360 = client.get(f"/api/v1/crm/accounts/{coxbit['id']}", headers=founder_h)
    assert acct_360.status_code == 200
    assert len(acct_360.json()["contacts"]) >= 1

    new_ct = client.post(
        f"/api/v1/crm/accounts/{coxbit['id']}/contacts",
        headers=ops_h,
        json={"full_name": "Priya Menon", "designation": "Engineering Manager", "email": "priya@coxbit.in"},
    )
    assert new_ct.status_code == 201, new_ct.text

    # 2. Bulk CSV Lead Import (Apollo / LinkedIn / Crunchbase)
    csv_payload = (
        "Company,Deal Title,Value,Contact Name,Email,Designation\n"
        "Madurai AutoTech,VisionGate Plant Deployment,11.5L,Karthik S,karthik@mat.in,VP Ops\n"
    )
    imp = client.post(
        "/api/v1/crm/leads/import-csv",
        headers=ops_h,
        json={"csv_text": csv_payload, "source": "Apollo"},
    )
    assert imp.status_code == 201, imp.text
    assert imp.json()["deals_imported"] == 1
    assert imp.json()["contacts_imported"] == 1

    # 3. Deal probability update & Celery stale-deal (>5d) + 30-day AMC renewal sweep
    deals = client.get("/api/v1/crm/deals", headers=founder_h).json()
    new_deal = next(d for d in deals if d["title"] == "VisionGate Plant Deployment")
    upd = client.patch(
        f"/api/v1/crm/deals/{new_deal['id']}",
        headers=ops_h,
        json={"probability_pct": 65},
    )
    assert upd.status_code == 200
    assert upd.json()["probability_pct"] == 65

    sweep = client.post("/api/v1/crm/alerts/sweep", headers=founder_h)
    assert sweep.status_code == 200, sweep.text
    assert sweep.json()["stale_deals_count"] >= 1
    assert sweep.json()["expiring_contracts_count"] >= 1

    worker_res = check_crm_alerts()
    assert worker_res["stale_deals_count"] >= 1

    # 4. Versioned Quotation + quotation_items + Commercial Quotation PDF export
    q1 = client.post(
        "/api/v1/crm/quotations",
        headers=ops_h,
        json={
            "quote_code": "Q-2026-099 v1",
            "client_name": "COXBIT Technologies",
            "subtotal_inr": 650000,
            "supply_type": "INTRA",
            "items": [
                {"description": "AI Edge Inference Module", "sac_code": "998314", "qty": 1, "rate": 650000}
            ],
        },
    )
    assert q1.status_code == 201, q1.text
    q2 = client.post(
        "/api/v1/crm/quotations",
        headers=ops_h,
        json={
            "quote_code": "Q-2026-099",
            "client_name": "COXBIT Technologies",
            "subtotal_inr": 720000,
            "bump_version": True,
        },
    )
    assert q2.status_code == 201, q2.text
    assert q2.json()["version"] == 2
    assert q2.json()["quote_code"] == "Q-2026-099 v2"

    q_pdf = client.get(f"/api/v1/crm/quotations/{q1.json()['id']}/pdf", headers=founder_h)
    assert q_pdf.status_code == 200
    assert q_pdf.headers["content-type"] == "application/pdf"
    assert q_pdf.content.startswith(b"%PDF-1.4")

    # 5. Interaction Log -> Create Follow-Up Task in Module 3 Projects
    logs = client.get("/api/v1/crm/interactions", headers=founder_h).json()
    assert len(logs) >= 1
    fup = client.post(
        f"/api/v1/crm/interactions/{logs[0]['id']}/followup-task",
        headers=ops_h,
        json={"priority": "High"},
    )
    assert fup.status_code == 201, fup.text
    assert fup.json()["task_code"].startswith("CRM-")
    assert fup.json()["already_exists"] is False
    # Calling again is idempotent
    fup2 = client.post(
        f"/api/v1/crm/interactions/{logs[0]['id']}/followup-task",
        headers=ops_h,
        json={},
    )
    assert fup2.json()["already_exists"] is True

    # 6. Signed magic-link token for Public Client Portal (/api/v1/portal/{token})
    ml = client.post(
        "/api/v1/crm/client-portal/magic-link",
        headers=founder_h,
        json={"account_name": "COXBIT Technologies", "expires_days": 14},
    )
    assert ml.status_code == 200, ml.text
    token = ml.json()["token"]

    assert client.get("/api/v1/portal/invalid.tampered.token").status_code == 401
    portal = client.get(f"/api/v1/portal/{token}")
    assert portal.status_code == 200, portal.text
    portal_json = portal.json()
    assert portal_json["client"] == "COXBIT Technologies"
    assert len(portal_json["invoices"]) >= 1

    # Invoice PDF download via portal token + cross-client IDOR check
    own_inv_id = portal_json["invoices"][0]["id"]
    inv_pdf = client.get(f"/api/v1/portal/{token}/invoices/{own_inv_id}/pdf")
    assert inv_pdf.status_code == 200
    assert inv_pdf.headers["content-type"] == "application/pdf"
    assert inv_pdf.content.startswith(b"%PDF-1.4")

    all_invs = client.get("/api/v1/finance/invoices", headers=founder_h).json()
    other_inv = next((i for i in all_invs if "COXBIT" not in i["client_name"]), None)
    if other_inv:
        assert client.get(f"/api/v1/portal/{token}/invoices/{other_inv['id']}/pdf").status_code == 403

    uat = client.post(
        f"/api/v1/portal/{token}/uat-signoff",
        json={"build_version": "3.4", "accepted_by": "Senthil Kumar", "remarks": "LGTM on staging"},
    )
    assert uat.status_code == 200, uat.text
    assert uat.json()["signed_off"] is True

    # 7. Workspace includes Module 6 live structures
    ws = client.get("/api/v1/dashboard/workspace", headers=founder_h).json()
    assert len(ws["crmAccountIds"]) >= 4
    assert coxbit["id"] in ws["crmAccountDetails"]
    assert "crm-alerts" in ws["alerts"]
    assert len(ws["quotationIds"]) >= 3
    assert len(ws["dealDetails"]) >= 5


def test_module7_grants_kyc_tranche_gate_indian_calendar_and_vault(client: TestClient):
    """Module 7: POST grants & knowledge_partners (bank/cancelled cheque KYC), GrantTranche missing-artifact
    gate, full Indian Pvt Ltd statutory calendar (AOC-4, MGT-7, DIR-3 KYC, ADT-1, GSTR-1/3B, TDS 24Q/26Q,
    Advance Tax, DPIIT/MSME) + T-30/T-15/T-5 alerts, encrypted Legal Vault upload & watermarked share link."""
    import base64

    founder_h = _auth_headers(client, "founder@nuvam.in")
    auditor_h = _auth_headers(client, "ca.ravi@nuvam.in")

    # 1. Knowledge Partner POST with IFSC & cancelled cheque validation
    bad_kp = client.post(
        "/api/v1/compliance/partners",
        headers=founder_h,
        json={
            "partner_name": "Invalid IFSC Lab",
            "partner_type": "Research lab",
            "contact_person": "Dr X",
            "bank_account_number": "1234567890",
            "ifsc_code": "BADCODE",
            "cancelled_cheque_uploaded": True,
            "cancelled_cheque_ref": "chq.pdf",
        },
    )
    assert bad_kp.status_code == 400

    ok_kp = client.post(
        "/api/v1/compliance/partners",
        headers=founder_h,
        json={
            "partner_name": "IIT Madras HTIC",
            "partner_type": "Research lab",
            "contact_person": "Prof Mohanasankar",
            "validity": "Dec 2028",
            "bank_account_number": "30987654321",
            "ifsc_code": "SBIN0001055",
            "cancelled_cheque_uploaded": True,
            "cancelled_cheque_ref": "htic_cancelled_cheque.pdf",
        },
    )
    assert ok_kp.status_code == 201, ok_kp.text
    assert ok_kp.json()["cancelled_cheque_verified"] is True
    assert ok_kp.json()["bank_account_masked"].endswith("4321")

    # 2. POST grant scheme
    g_res = client.post(
        "/api/v1/compliance/grants",
        headers=founder_h,
        json={
            "name": "DST NIDHI Prayas",
            "scheme_code": "NIDHI-PRY",
            "sanctioned_amount": 1500000,
            "company_match_pct": 10,
            "knowledge_partner_id": ok_kp.json()["id"],
        },
    )
    assert g_res.status_code == 201, g_res.text
    assert g_res.json()["scheme_code"] == "NIDHI-PRY"

    # 3. GrantTranche missing-artifact gate blocks dispatch until UC + SoE + Audit Report uploaded
    tranches = client.get("/api/v1/compliance/tranches", headers=founder_h).json()
    t3 = next(t for t in tranches if not (t["uc_uploaded"] and t["soe_uploaded"] and t["audit_report_uploaded"]))
    blocked_dispatch = client.post(
        f"/api/v1/compliance/tranches/{t3['id']}/dispatch",
        headers=founder_h,
        json={"tracking_id": "EE998877661IN"},
    )
    assert blocked_dispatch.status_code == 400
    assert "missing mandatory artifacts" in blocked_dispatch.json()["detail"].lower()

    art_ok = client.patch(
        f"/api/v1/compliance/tranches/{t3['id']}/artifacts",
        headers=founder_h,
        json={"uc_uploaded": True, "soe_uploaded": True, "audit_report_uploaded": True},
    )
    assert art_ok.status_code == 200

    ok_dispatch = client.post(
        f"/api/v1/compliance/tranches/{t3['id']}/dispatch",
        headers=founder_h,
        json={"tracking_id": "EE998877661IN", "status": "In Progress"},
    )
    assert ok_dispatch.status_code == 200, ok_dispatch.text
    assert ok_dispatch.json()["tracking_id"] == "EE998877661IN"

    # 4. Full Indian Pvt Ltd statutory calendar check & SRN/ARN update
    obs = client.get("/api/v1/compliance/obligations", headers=founder_h).json()
    form_names = " ".join(o["form_name"] for o in obs)
    for expected in ("AOC-4", "MGT-7", "DIR-3 KYC", "ADT-1", "GSTR-1", "GSTR-3B", "TDS 24Q", "TDS 26Q", "Advance Tax", "MSME"):
        assert expected in form_names, f"Missing {expected} from seeded Indian statutory calendar"

    pending_ob = next(o for o in obs if o["status"] == "Upcoming")
    upd_ob = client.patch(
        f"/api/v1/compliance/obligations/{pending_ob['id']}",
        headers=founder_h,
        json={"status": "Filed", "srn_arn": "ARN AA33120987654Z"},
    )
    assert upd_ob.status_code == 200
    assert upd_ob.json()["srn_arn"] == "ARN AA33120987654Z"
    assert upd_ob.json()["status"] == "Filed"

    # Auditor (Read + Export) can read Legal Vault & generate watermarked share link
    vault = client.get("/api/v1/compliance/vault", headers=auditor_h).json()
    assert len(vault) >= 4
    folder_id = vault[0]["id"]

    # 5. Encrypted OCI/S3 Legal Vault upload + Watermarked temporary share download
    raw_doc = b"Board Resolution: Approved EDII-TN Grant Utilization FY 2026-27."
    up = client.post(
        f"/api/v1/compliance/vault/{folder_id}/upload",
        headers=founder_h,
        json={
            "filename": "board_resolution_fy27.txt",
            "content_base64": base64.b64encode(raw_doc).decode("ascii"),
            "content_type": "text/plain",
        },
    )
    assert up.status_code == 201, up.text
    uploaded_file_id = up.json()["id"]

    share = client.post(
        f"/api/v1/compliance/vault/{folder_id}/share-link",
        headers=auditor_h,
        json={"file_id": uploaded_file_id, "recipient": "CA Ravi Statutory Audit", "expires_seconds": 900},
    )
    assert share.status_code == 200, share.text
    dl_path = share.json()["watermarked_download_path"]

    dl = client.get(dl_path)
    assert dl.status_code == 200, dl.text
    assert b"Board Resolution" in dl.content
    assert b"CONFIDENTIAL WATERMARK" in dl.content
    assert b"CA Ravi Statutory Audit" in dl.content

    # Tampered share token fails
    assert client.get("/api/v1/compliance/vault/download/tampered.token.sig").status_code == 401

    # 6. Workspace includes Module 7 live annual calendar & drawers
    ws = client.get("/api/v1/dashboard/workspace", headers=founder_h).json()
    assert len(ws["annualStatutoryEvents"]) >= 10
    assert len(ws["trancheIds"]) >= 4
    assert len(ws["obligationIds"]) >= 10
    assert folder_id in ws["vaultDetails"]
    assert len(ws["vaultDetails"][folder_id]["files"]) >= 1


def test_module8_infra_assets_heartbeat_cloud_pnl_uptime_incidents_and_secrets(client: TestClient):
    """Module 8: asset_assignments & saas_licenses, custody assignment + Asset Handover PDF,
    GPU node heartbeat (>85% disk alert), cloud-cost sync -> Finance Project P&L,
    uptime health-check pinger + POST/PATCH incidents, and 90-day secret-rotation / HRMS offboarding hook."""
    founder_h = _auth_headers(client, "founder@nuvam.in")

    # 1. Asset Custody Assignment + History + Handover PDF
    hw_list = client.get("/api/v1/infra/hardware", headers=founder_h).json()
    target_hw = hw_list[0]
    assign = client.post(
        f"/api/v1/infra/hardware/{target_hw['id']}/assign",
        headers=founder_h,
        json={"holder_name": "Divya S", "condition_notes": "Clean chassis + USB-C adapter"},
    )
    assert assign.status_code == 201, assign.text
    assert assign.json()["asset"]["holder_name"] == "Divya S"

    history = client.get(f"/api/v1/infra/hardware/{target_hw['id']}/assignments", headers=founder_h)
    assert history.status_code == 200
    assert len(history.json()) >= 2

    pdf = client.get(f"/api/v1/infra/hardware/{target_hw['id']}/handover-pdf", headers=founder_h)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-1.4")

    # 2. SaaS Licenses list & creation
    saas = client.post(
        "/api/v1/infra/saas-licenses",
        headers=founder_h,
        json={
            "tool_name": "Cursor Pro Team",
            "vendor": "Anysphere",
            "seat_count": 8,
            "assigned_to": "Engineering",
            "monthly_cost_inr": 13600,
        },
    )
    assert saas.status_code == 201, saas.text
    assert len(client.get("/api/v1/infra/saas-licenses", headers=founder_h).json()) >= 4

    # 3. GPU node heartbeat (>85% disk triggers Critical + notification)
    assert client.post("/api/v1/infra/nodes/heartbeat", json={"node_name": "GPU Node 1", "gpu_pct": 80, "disk_pct": 91, "ram_pct": 60}).status_code == 401
    hb = client.post(
        "/api/v1/infra/nodes/heartbeat",
        headers={"x-infra-secret": "vg-dev-webhook-secret"},
        json={"node_name": "GPU Node 1", "gpu_pct": 82, "disk_pct": 91, "ram_pct": 65, "cpu_temp_c": 69},
    )
    assert hb.status_code == 201, hb.text
    assert hb.json()["status"] == "Critical"
    assert hb.json()["disk_alert"] is True

    # 4. Cloud-cost sync feeding Finance Project P&L
    clouds = client.get("/api/v1/infra/cloud", headers=founder_h).json()
    sync_res = client.post(
        "/api/v1/infra/cloud/sync",
        headers=founder_h,
        json={"resource_id": clouds[0]["id"], "updated_monthly_cost_inr": 19500},
    )
    assert sync_res.status_code == 200, sync_res.text
    assert float(sync_res.json()["total_cloud_inr"]) >= 26300
    assert "projects" in sync_res.json()

    worker_sync = sync_cloud_costs()
    assert worker_sync["status"] == "synced"

    # 5. Automated uptime health-check pinger + POST / PATCH /infra/incidents
    ping_res = client.post(
        "/api/v1/infra/uptime/ping",
        headers=founder_h,
        json={"probes": [{"service": "VisionGate API", "status": "Degraded", "reason": "High p99 latency"}]},
    )
    assert ping_res.status_code == 200, ping_res.text
    assert len(ping_res.json()["incidents_opened"]) == 1

    worker_ping = ping_uptime_endpoints()
    assert worker_ping["checked_count"] == 3

    inc_c = client.post(
        "/api/v1/infra/incidents",
        headers=founder_h,
        json={
            "service_name": "peoplesync.in",
            "severity": "High",
            "mttr_label": "15 min",
            "root_cause": "TLS handshake timeout",
            "timeline_notes": "Detected at 10:02 -> Resolved at 10:17",
            "action_items": "Enable connection keepalive",
            "status": "Investigating",
        },
    )
    assert inc_c.status_code == 201, inc_c.text
    inc_id = inc_c.json()["id"]

    inc_u = client.patch(
        f"/api/v1/infra/incidents/{inc_id}",
        headers=founder_h,
        json={"status": "Resolved", "mttr_label": "12 min"},
    )
    assert inc_u.status_code == 200
    assert inc_u.json()["status"] == "Resolved"

    # 6. 90-day secret rotation sweep & HRMS offboarding trigger
    sec_sweep = client.post("/api/v1/infra/secrets/rotation-sweep", headers=founder_h)
    assert sec_sweep.status_code == 200
    assert sec_sweep.json()["rotation_required_count"] >= 1

    offboard = client.get("/api/v1/hrms/offboarding/Rohit%20P", headers=founder_h)
    assert offboard.status_code == 200
    assert "secret_rotation_checklist" in offboard.json()
    assert len(offboard.json()["secret_rotation_checklist"]) >= 1

    worker_sec = sweep_infra_secrets_and_nodes()
    assert worker_sec["rotation_required_count"] >= 1

    # 7. Workspace includes Module 8 live IDs & details
    ws = client.get("/api/v1/dashboard/workspace", headers=founder_h).json()
    assert len(ws["assetIds"]) >= 3
    assert target_hw["id"] in ws["assetDetails"]
    assert len(ws["secretIds"]) >= 2
    assert inc_id in ws["incidentDetails"]


def test_module9_kb_wiki_revisions_diff_sops_adrs_moms_and_brand_assets(client):
    founder_h = _auth_headers(client, "founder@nuvam.in")
    eng_h = _auth_headers(client, "divya@nuvam.in")

    # 1. Wiki create, search, update, revisions, and unified diff
    create_wiki = client.post(
        "/api/v1/kb/wiki",
        json={
            "slug": "m9-rag-pipeline",
            "section": "Engineering",
            "title": "RAG Pipeline Standards",
            "body": "Initial chunking strategy uses 512 tokens with hybrid BM25 + dense vector retrieval.",
            "code_snippet": "CHUNK_SIZE = 512\nOVERLAP = 64",
            "change_summary": "Initial draft",
        },
        headers=founder_h,
    )
    assert create_wiki.status_code == 201
    wiki_v1 = create_wiki.json()
    assert wiki_v1["slug"] == "m9-rag-pipeline"
    assert wiki_v1["version_num"] >= 1

    search_res = client.get("/api/v1/kb/wiki?q=BM25", headers=eng_h)
    assert search_res.status_code == 200
    assert any(p["slug"] == "m9-rag-pipeline" for p in search_res.json())

    update_wiki = client.put(
        "/api/v1/kb/wiki/m9-rag-pipeline",
        json={
            "title": "RAG Pipeline Standards v2",
            "body": "Updated chunking strategy uses 768 tokens with hybrid BM25 + pgvector HNSW retrieval.",
            "code_snippet": "CHUNK_SIZE = 768\nOVERLAP = 96",
            "change_summary": "Switch to pgvector HNSW",
        },
        headers=eng_h,
    )
    assert update_wiki.status_code == 200
    assert update_wiki.json()["version_num"] > wiki_v1["version_num"]

    revs = client.get("/api/v1/kb/wiki/m9-rag-pipeline/revisions", headers=eng_h)
    assert revs.status_code == 200
    assert len(revs.json()) >= 2

    diff_res = client.get("/api/v1/kb/wiki/m9-rag-pipeline/diff", headers=eng_h)
    assert diff_res.status_code == 200
    diff_body = diff_res.json()
    assert diff_body["to_version"] > diff_body["from_version"]
    assert "unified_diff" in diff_body
    assert len(diff_body["lines"]) >= 1

    # 2. SOP create, update, and idempotent read confirmation
    sop_create = client.post(
        "/api/v1/kb/sops",
        json={
            "title": "SOP-09 Incident Post-Mortem",
            "department": "Engineering",
            "department_steps": "3-step incident response & post-mortem",
            "content_markdown": "## Incident Post-Mortem\nComplete within 48 hours of resolution.",
        },
        headers=founder_h,
    )
    assert sop_create.status_code == 201
    sop_id = sop_create.json()["id"]

    sop_upd = client.put(
        f"/api/v1/kb/sops/{sop_id}",
        json={"department": "DevOps & SRE"},
        headers=founder_h,
    )
    assert sop_upd.status_code == 200
    assert sop_upd.json()["department"] == "DevOps & SRE"

    c1 = client.post(f"/api/v1/kb/sops/{sop_id}/confirm-read", headers=eng_h)
    assert c1.status_code == 200
    count_after_first = len(c1.json()["read_confirmations"])
    c2 = client.post(f"/api/v1/kb/sops/{sop_id}/confirm-read", headers=eng_h)
    assert c2.status_code == 200
    assert len(c2.json()["read_confirmations"]) == count_after_first

    # 3. ADR create & update
    adr_create = client.post(
        "/api/v1/kb/adrs",
        json={
            "code": "ADR-099",
            "title": "Use PostgreSQL tsvector GIN for Wiki Search",
            "status": "Proposed",
            "date_label": "Dec 2026",
            "author": "Divya K",
            "context_md": "Need fast full-text search without external Elastic cluster.",
            "decision_md": "Add generated tsvector + GIN index on kb.wiki_pages.",
            "consequences_md": "Zero extra infra cost; SQLite test fallback supported.",
        },
        headers=eng_h,
    )
    assert adr_create.status_code == 201
    adr_id = adr_create.json()["id"]

    adr_upd = client.put(
        f"/api/v1/kb/adrs/{adr_id}",
        json={"status": "Accepted"},
        headers=founder_h,
    )
    assert adr_upd.status_code == 200
    assert adr_upd.json()["status"] == "Accepted"

    # 4. Structured MoM create, update, and convert-to-sprint-task
    mom_create = client.post(
        "/api/v1/kb/mom",
        json={
            "meeting_title": "M9 Knowledge Sync",
            "attendees": "Founder, Divya K",
            "agenda_notes": "Reviewed SOP tracking and Wiki diffs.",
            "actions": [
                {"action_text": "Publish incident SOP v2", "owner_name": "Divya K", "done": False}
            ],
        },
        headers=founder_h,
    )
    assert mom_create.status_code == 201
    created_actions = mom_create.json()
    mom_id = created_actions[0]["id"] if isinstance(created_actions, list) else created_actions["id"]

    mom_upd = client.put(
        f"/api/v1/kb/mom/{mom_id}",
        json={"done": True},
        headers=eng_h,
    )
    assert mom_upd.status_code == 200

    mom_task = client.post(f"/api/v1/kb/mom/{mom_id}/convert-task", headers=founder_h)
    assert mom_task.status_code == 201
    assert mom_task.json()["task_code"].startswith("NOS-")

    # 5. Brand Assets list, create & download
    ba_list = client.get("/api/v1/kb/brand-assets", headers=eng_h)
    assert ba_list.status_code == 200
    assert len(ba_list.json()) >= 1

    ba_create = client.post(
        "/api/v1/kb/brand-assets",
        json={
            "asset_name": "PeopleSync Icon Badge",
            "category": "Logo Pack",
            "format_label": "SVG · 4 KB",
            "description": "Compact sidebar badge",
            "hex_or_meta": "#4F46E5",
            "download_content": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><circle cx='12' cy='12' r='10'/></svg>",
            "mime_type": "image/svg+xml",
        },
        headers=founder_h,
    )
    assert ba_create.status_code == 201
    ba_id = ba_create.json()["id"]

    ba_dl = client.get(f"/api/v1/kb/brand-assets/{ba_id}/download", headers=eng_h)
    assert ba_dl.status_code == 200
    assert "<svg" in ba_dl.text

    # 6. Workspace includes Module 9 live payloads
    ws = client.get("/api/v1/dashboard/workspace", headers=founder_h).json()
    assert len(ws["sopDetails"]) >= 1
    assert adr_id in ws["adrIds"]
    assert adr_id in ws["adrDetails"]
    assert len(ws["momItems"]) >= 1
    assert len(ws["brandAssets"]) >= 1
    assert any(p.get("id") == "m9-rag-pipeline" and p.get("db_id") for p in ws["wikiPages"])


def _compute_rfc6238_code(secret: str) -> str:
    import base64
    import hashlib
    import hmac
    import struct
    import time

    key = base64.b32decode(secret.upper() + "=" * ((8 - len(secret) % 8) % 8))
    msg = struct.pack(">Q", int(time.time()) // 30)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    pos = digest[-1] & 0x0F
    truncated = struct.unpack(">I", digest[pos : pos + 4])[0] & 0x7FFFFFFF
    return f"{truncated % 1000000:06d}"


def test_module10_admin_2fa_sessions_invite_roles_redaction_rules_webhooks_and_backup(client):
    founder_h = _auth_headers(client, "founder@nuvam.in")
    eng_h = _auth_headers(client, "divya@nuvam.in")

    # 1. Invite User -> Login -> Change Password -> TOTP 2FA setup/enable/verify/login/disable
    inv = client.post(
        "/api/v1/admin/users/invite",
        json={
            "full_name": "Kiran M10",
            "email": "kiran.m10@nuvam.in",
            "role_name": "Operations",
        },
        headers=founder_h,
    )
    assert inv.status_code == 201
    temp_pw = inv.json()["temporary_password"]
    kiran_id = inv.json()["id"]
    assert inv.json()["must_reset_password"] is True

    # Accept policy for Kiran so RBAC endpoints work cleanly
    k_login = client.post(
        "/api/v1/auth/login",
        json={"email": "kiran.m10@nuvam.in", "password": temp_pw},
    )
    assert k_login.status_code == 200
    k_token = k_login.json()["access_token"]
    k_sid = k_login.json()["session_id"]
    k_h = {"Authorization": f"Bearer {k_token}"}

    # Rotate password
    chg = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": temp_pw, "new_password": "Kiran#New2026"},
        headers=k_h,
    )
    assert chg.status_code == 200
    assert chg.json()["must_reset_password"] is False

    # Setup TOTP 2FA
    t_setup = client.post("/api/v1/auth/2fa/setup", headers=k_h)
    assert t_setup.status_code == 200
    totp_secret = t_setup.json()["secret"]
    assert "otpauth://totp/PeopleSync:" in t_setup.json()["otpauth_uri"]

    bad_enable = client.post("/api/v1/auth/2fa/enable", json={"code": "000000"}, headers=k_h)
    # Only fail if 000000 doesn't miraculously match current 30s slot
    live_code = _compute_rfc6238_code(totp_secret)
    if live_code != "000000":
        assert bad_enable.status_code == 400

    ok_enable = client.post("/api/v1/auth/2fa/enable", json={"code": live_code}, headers=k_h)
    assert ok_enable.status_code == 200
    assert ok_enable.json()["mfa_enabled"] is True

    ok_verify = client.post("/api/v1/auth/2fa/verify", json={"code": live_code}, headers=k_h)
    assert ok_verify.status_code == 200
    assert ok_verify.json()["valid"] is True

    # Login now requires TOTP code
    no_totp = client.post(
        "/api/v1/auth/login",
        json={"email": "kiran.m10@nuvam.in", "password": "Kiran#New2026"},
    )
    assert no_totp.status_code == 401
    with_totp = client.post(
        "/api/v1/auth/login",
        json={"email": "kiran.m10@nuvam.in", "password": "Kiran#New2026", "totp_code": live_code},
    )
    assert with_totp.status_code == 200

    # 2. Session revocation (DELETE /admin/sessions/{id}) immediately invalidates Bearer token
    sess_list = client.get("/api/v1/admin/sessions", headers=founder_h)
    assert sess_list.status_code == 200
    assert any(s["id"] == k_sid for s in sess_list.json())

    rev_k = client.delete(f"/api/v1/admin/sessions/{k_sid}", headers=founder_h)
    assert rev_k.status_code == 200
    assert rev_k.json()["revoked"] is True

    rejected_after_revoke = client.get("/api/v1/auth/me", headers=k_h)
    assert rejected_after_revoke.status_code == 401

    # 3. Force-Reset Password + Global Kill-Switch + HRMS Offboarding kill-switch
    k2_token = with_totp.json()["access_token"]
    k2_h = {"Authorization": f"Bearer {k2_token}"}
    rst = client.post(
        f"/api/v1/admin/users/{kiran_id}/reset-password",
        json={"revoke_sessions": True},
        headers=founder_h,
    )
    assert rst.status_code == 200
    assert rst.json()["must_reset_password"] is True
    assert rst.json()["sessions_revoked"] >= 1
    assert client.get("/api/v1/auth/me", headers=k2_h).status_code == 401

    # Login once more with reset password then finalize offboarding via HRMS
    k3_login = client.post(
        "/api/v1/auth/login",
        json={"email": "kiran.m10@nuvam.in", "password": rst.json()["temporary_password"], "totp_code": live_code},
    )
    assert k3_login.status_code == 200
    k3_h = {"Authorization": f"Bearer {k3_login.json()['access_token']}"}

    off_fin = client.post("/api/v1/hrms/offboarding/Kiran%20M10/finalize", headers=founder_h)
    assert off_fin.status_code == 200
    assert off_fin.json()["cleared"] is True
    assert off_fin.json()["sessions_revoked"] >= 1
    assert off_fin.json()["user_status"] == "Offboarded"
    assert client.get("/api/v1/auth/me", headers=k3_h).status_code == 401

    # 4. Custom Role creation & dynamic RBAC resolution
    custom_role = client.post(
        "/api/v1/admin/roles",
        json={
            "name": "QA Lead",
            "display_name": "QA & Release Lead",
            "description": "Projects Write, KB Read, no Finance",
            "permissions": ["N", "N", "W", "N", "S", "N", "N", "R", "R", "N"],
        },
        headers=founder_h,
    )
    assert custom_role.status_code == 201
    assert "QA Lead" in custom_role.json()["rbac_matrix"]
    assert client.get("/api/v1/admin/rbac", headers=founder_h).json()["matrix"]["QA Lead"][2] == "W"

    # 5. Field-level response redaction: Engineer sees [REDACTED] on billing/project commercial fields; Founder sees values
    ms_founder = client.get("/api/v1/projects/milestones", headers=founder_h).json()
    ms_eng = client.get("/api/v1/projects/milestones", headers=eng_h).json()
    assert len(ms_founder) >= 1 and len(ms_eng) >= 1
    assert ms_founder[0]["amount"] != "[REDACTED]"
    assert ms_eng[0]["amount"] == "[REDACTED]"
    assert ms_eng[0]["redacted"] is True

    proj_eng = client.get("/api/v1/projects", headers=eng_h).json()
    assert proj_eng[0]["quoted_hours"] == "[REDACTED]"
    assert proj_eng[0]["budget_burn_pct"] == "[REDACTED]"

    # 6. PUT / DELETE on automation_rules & filterable JSON-diff audit logs
    rule_c = client.post(
        "/api/v1/admin/rules",
        json={
            "name": "M10 Temp Rule",
            "trigger_event": "Invoice overdue",
            "condition_expr": "Overdue > 10 days",
            "action_expr": "Alert Finance",
        },
        headers=founder_h,
    )
    assert rule_c.status_code == 201
    r_id = rule_c.json()["id"]

    rule_u = client.put(
        f"/api/v1/admin/rules/{r_id}",
        json={"condition_expr": "Overdue > 14 days", "is_active": False},
        headers=founder_h,
    )
    assert rule_u.status_code == 200
    assert rule_u.json()["is_active"] is False

    rule_d = client.delete(f"/api/v1/admin/rules/{r_id}", headers=founder_h)
    assert rule_d.status_code == 200
    assert rule_d.json()["deleted"] is True

    filtered_audits = client.get("/api/v1/admin/audit-logs?module=Admin&q=Update%20rule", headers=founder_h)
    assert filtered_audits.status_code == 200
    assert any(a["action"] == "Update rule" and a["old_values"] and a["new_values"] for a in filtered_audits.json())

    # 7. Webhook Test Console & Real DB Backup + Restore Checksum Verification
    wh_test = client.post(
        "/api/v1/admin/webhooks/test",
        json={"provider": "VisionGate API", "event_name": "device.ping", "payload": {"node": "VG-01"}},
        headers=founder_h,
    )
    assert wh_test.status_code == 201
    assert wh_test.json()["signature"].startswith("sha256=")
    assert wh_test.json()["http_status"] == 200

    bak_api = client.post("/api/v1/admin/backups/trigger", headers=founder_h)
    assert bak_api.status_code == 200
    assert bak_api.json()["restore_verified"] is True
    assert len(bak_api.json()["sha256_checksum"]) == 64
    assert bak_api.json()["tables_verified"] >= 10

    bak_worker = run_encrypted_backup()
    assert bak_worker["restore_verified"] is True

    # 8. Workspace carries Module 10 live state
    ws = client.get("/api/v1/dashboard/workspace", headers=founder_h).json()
    assert len(ws["adminUsers"]) >= 8
    assert len(ws["adminSessions"]) >= 1
    assert len(ws["automationRules"]) >= 1
    assert len(ws["auditIds"]) >= 1
    assert len(ws["backupSnapshots"]) >= 1
    assert "QA Lead" in ws["rbacMatrix"]


def test_module11_mobile_checkin_and_expense_receipt(client):
    import base64

    eng_h = _auth_headers(client, "divya@nuvam.in")

    # 1. Out-of-geofence check-in blocked (Chennai coordinates vs Coimbatore HQ)
    far_res = client.post(
        "/api/v1/hrms/mobile/checkin",
        json={
            "checkin_time": "09:10",
            "latitude": 13.0827,
            "longitude": 80.2707,
            "wifi_bssid": "aa:bb:cc:dd:ee:01",
            "biometric_verified": True,
        },
        headers=eng_h,
    )
    assert far_res.status_code == 403

    # 2. In-geofence + BSSID + biometric check-in succeeds (with offline replay flag)
    ok_res = client.post(
        "/api/v1/hrms/mobile/checkin",
        json={
            "checkin_time": "09:05",
            "latitude": 11.0169,
            "longitude": 76.9559,
            "wifi_bssid": "aa:bb:cc:dd:ee:01",
            "biometric_verified": True,
            "offline_recorded_at": "2026-12-12T03:35:00Z",
        },
        headers=eng_h,
    )
    assert ok_res.status_code == 201
    assert ok_res.json()["status"] == "checked_in"
    assert ok_res.json()["bssid_verified"] is True
    assert ok_res.json()["offline_replayed"] is True

    # 3. Mobile camera receipt upload -> linked to Finance expense claim
    rcpt = client.post(
        "/api/v1/finance/expenses/receipt",
        json={
            "filename": "cab-bill-dec12.jpg",
            "content_base64": base64.b64encode(b"FAKEJPEGDATA12345").decode("ascii"),
            "content_type": "image/jpeg",
        },
        headers=eng_h,
    )
    assert rcpt.status_code == 201
    receipt_key = rcpt.json()["receipt_key"]
    assert receipt_key.startswith("vault/receipts/")

    exp = client.post(
        "/api/v1/finance/expenses",
        json={
            "category": "Travel",
            "cost_center": "VisionGate",
            "amount": "850.00",
            "expense_type": "CLAIM",
            "receipt_key": receipt_key,
        },
        headers=eng_h,
    )
    assert exp.status_code == 201
    assert exp.json()["receipt_key"] == receipt_key


def test_module12_rate_limit_razorpay_webhook_integrations_and_alembic(client):
    import ast
    import asyncio
    import hashlib
    import hmac
    import json

    from app.core.integrations import (
        generate_presigned_object_url,
        send_email_message,
        send_whatsapp_message,
    )

    founder_h = _auth_headers(client, "founder@nuvam.in")

    # 1. Razorpay / UPI Webhook signature verification + idempotent invoice settlement
    inv_res = client.post(
        "/api/v1/finance/invoices",
        json={
            "invoice_number": "INV-RZP-100",
            "client_name": "COXBIT Technologies",
            "supply_type": "INTRA",
            "items": [{"description": "UPI Retainer", "qty": "1", "rate": "10000.00"}],
        },
        headers=founder_h,
    )
    assert inv_res.status_code == 201

    rzp_payload = json.dumps(
        {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_M12TEST99",
                        "amount": 1180000,
                        "method": "upi",
                        "notes": {"invoice_number": "INV-RZP-100"},
                    }
                }
            },
        }
    ).encode("utf-8")

    bad_sig = client.post(
        "/api/v1/finance/webhooks/razorpay",
        content=rzp_payload,
        headers={"Content-Type": "application/json", "X-Razorpay-Signature": "deadbeef"},
    )
    assert bad_sig.status_code == 401

    good_sig = hmac.new(
        get_settings().razorpay_webhook_secret.encode("utf-8"),
        rzp_payload,
        hashlib.sha256,
    ).hexdigest()
    ok_rzp = client.post(
        "/api/v1/finance/webhooks/razorpay",
        content=rzp_payload,
        headers={"Content-Type": "application/json", "X-Razorpay-Signature": good_sig},
    )
    assert ok_rzp.status_code == 200
    assert ok_rzp.json()["status"] == "settled"
    assert ok_rzp.json()["invoice_status"] == "Paid"

    dup_rzp = client.post(
        "/api/v1/finance/webhooks/razorpay",
        content=rzp_payload,
        headers={"Content-Type": "application/json", "X-Razorpay-Signature": good_sig},
    )
    assert dup_rzp.status_code == 200
    assert dup_rzp.json()["status"] == "already_processed"

    # 2. Connector helpers (OCI presign, Resend/SMTP, WhatsApp dry-run fallback)
    presigned = generate_presigned_object_url("legal/nda.pdf", expires_seconds=900)
    assert "legal/nda.pdf" in presigned
    email_res = asyncio.run(
        send_email_message(recipients=["founder@nuvam.in"], subject="Test", body_text="Hello")
    )
    assert email_res["channel"] == "DryRun"
    wa_res = asyncio.run(send_whatsapp_message(recipient_phone="919999999999", message_text="Test alert"))
    assert wa_res["channel"] == "DryRun"

    # 3. slowapi rate-limiting middleware enforces HTTP 429 on /api/v1/auth/login
    os.environ["AUTH_RATE_LIMIT_LOGIN"] = "3/minute"
    get_settings.cache_clear()
    try:
        statuses = []
        for _ in range(4):
            r = client.post(
                "/api/v1/auth/login",
                json={"email": "founder@nuvam.in", "password": "wrong-password"},
                headers={"X-Forwarded-For": "198.51.100.77"},
            )
            statuses.append(r.status_code)
        assert 429 in statuses
    finally:
        os.environ["AUTH_RATE_LIMIT_LOGIN"] = "120/minute"
        get_settings.cache_clear()

    # 4. Initial Alembic migration covers all 10 schemas, GIN, RLS, and monthly partitioning
    mig_path = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "0001_initial_10_schemas.py"
    assert mig_path.exists()
    mig_src = mig_path.read_text(encoding="utf-8")
    ast.parse(mig_src)
    for schema_name in ("core_iam", "finance", "projects", "internships", "hrms", "crm", "compliance", "infra", "kb", "audit"):
        assert schema_name in mig_src
    assert "ENABLE ROW LEVEL SECURITY" in mig_src
    assert "audit.ensure_monthly_partition" in mig_src
    assert "ix_kb_wiki_pages_search_tsv" in mig_src




