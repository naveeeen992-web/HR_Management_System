"""Idempotent database seeder for all 10 PeopleSync modules and 8 RBAC roles."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import DEFAULT_RBAC_MATRIX, MODULE_NAMES
from app.core.security import encrypt_kyc_value, hash_password, mask_aadhaar, mask_pan, verify_password
from app.domains.compliance.models import (
    ComplianceObligation,
    Grant,
    GrantTranche,
    KnowledgePartner,
    LegalDocument,
    VaultFile,
)
from app.domains.crm.models import Contact, Contract, CrmAccount, Deal, InteractionLog, Quotation, QuotationItem
from app.domains.finance.models import (
    Account,
    BankStatementLine,
    Expense,
    GrantLedger,
    Invoice,
    Payment,
    PayrollRun,
    Payslip,
)
from app.domains.hrms.models import (
    AppraisalReview,
    AttendanceLog,
    EmployeeProfile,
    Holiday,
    LeaveRequest,
    LeaveType,
    OKR,
    PolicyAcknowledgment,
    UserPolicyAcceptance,
)
from app.domains.iam_audit.models import (
    AuditLog,
    AutomationRule,
    BackupSnapshot,
    NotificationItem,
    Role,
    RolePermission,
    User,
    WebhookDelivery,
)
from app.domains.infra.models import (
    AssetAssignment,
    CloudResource,
    DomainSslLicense,
    HardwareAsset,
    Incident,
    SaasLicense,
    SecretMetadata,
    ServerGpuNode,
)
from app.domains.internships.models import (
    Applicant,
    Certificate,
    Cohort,
    Intern,
    InternStandup,
    InterviewScorecard,
    MentorReview,
)
from app.domains.kb.models import (
    AdrRecord,
    BrandAsset,
    MeetingMinuteAction,
    SopItem,
    WikiPage,
    WikiRevision,
)
from app.domains.projects.models import (
    BugReport,
    ChangeRequest,
    Milestone,
    Project,
    Release,
    RiceFeature,
    RoadmapItem,
    Sprint,
    Task,
    TaskComment,
    TimeLog,
)

DEMO_USERS = [
    ("founder@nuvam.in", "Vikram Nair", "Founder", "Founder / Director", "Founder#Nuvam26"),
    ("admin@nuvam.in", "System Admin", "Admin", "Admin", "Admin#Nuvam26"),
    ("ops@nuvam.in", "Meena Krishnan", "Operations", "Operations / PM", "Ops#Nuvam26"),
    ("finance@nuvam.in", "Priya Finance", "Finance", "Finance", "Finance#Nuvam26"),
    ("lead@nuvam.in", "Karthik Raja", "Tech Lead", "Tech Lead / Mentor", "Lead#Nuvam26"),
    ("divya@nuvam.in", "Divya S", "Engineer", "Engineer", "Eng#Nuvam26"),
    ("aarav@nuvam.in", "Aarav Menon", "Intern", "Intern", "Intern#Nuvam26"),
    ("ca.ravi@nuvam.in", "CA Ravi", "Auditor", "External CA / Auditor", "Audit#Nuvam26"),
]


async def _sync_existing_seed_records(db: AsyncSession) -> None:
    """Ensure existing DBs have unique credentials, PeopleSync naming, and full baseline rows."""
    changed = False
    for email, full_name, _, _, unique_pw in DEMO_USERS:
        u = await db.scalar(select(User).where(User.email == email))
        if u:
            if verify_password("NuvamOS@2026", u.password_hash):
                u.password_hash = hash_password(unique_pw)
                changed = True
            if u.full_name != full_name:
                u.full_name = full_name
                changed = True

    old_emp = await db.scalar(
        select(EmployeeProfile).where(EmployeeProfile.full_name == "Nithinprabu V")
    )
    if old_emp:
        old_emp.full_name = "Vikram Nair"
        changed = True

    old_proj = await db.scalar(select(Project).where(Project.name.like("%Nuvam Attend%")))
    if old_proj:
        old_proj.name = "PeopleSync Attend (Flutter)"
        changed = True

    # Ensure extra baseline rows exist if DB was seeded with the smaller v1 dataset.
    if (await db.scalar(select(Invoice).where(Invoice.invoice_number == "INV-2026-0141"))) is None:
        db.add_all(
            [
                Invoice(
                    invoice_number="INV-2026-0141",
                    client_name="Kongu Precision Pvt Ltd",
                    client_gstin="33AABCK9012P1ZQ",
                    supply_type="INTRA",
                    subtotal=Decimal("569491.53"),
                    cgst=Decimal("51254.24"),
                    sgst=Decimal("51254.23"),
                    igst=Decimal("0.00"),
                    total_amount=Decimal("672000.00"),
                    tds_amount=Decimal("56949.15"),
                    net_receivable=Decimal("615050.85"),
                    due_date="Dec 26",
                    status="Sent",
                ),
                Invoice(
                    invoice_number="INV-2026-0143",
                    client_name="COXBIT Technologies",
                    client_gstin="33AAFCC1234K1Z2",
                    supply_type="INTRA",
                    subtotal=Decimal("411016.95"),
                    cgst=Decimal("36991.53"),
                    sgst=Decimal("36991.52"),
                    igst=Decimal("0.00"),
                    total_amount=Decimal("485000.00"),
                    tds_amount=Decimal("41101.70"),
                    net_receivable=Decimal("443898.30"),
                    due_date="Jan 05",
                    status="Draft",
                ),
            ]
        )
        changed = True

    if (await db.scalar(select(Project).where(Project.name == "PeopleSync Attend (Flutter)"))) is None:
        db.add(
            Project(
                name="PeopleSync Attend (Flutter)",
                project_type="INTERNAL_PRODUCT",
                lead_name="Lakshmi N",
                budget_burn_pct=47,
                health="Green",
            )
        )
        changed = True

    if (await db.scalar(select(WikiPage).where(WikiPage.slug == "api-guidelines"))) is None:
        db.add_all(
            [
                WikiPage(
                    slug="api-guidelines",
                    section="Engineering",
                    title="API guidelines",
                    meta_label="v9 · edited by Divya S · REST + Webhook contracts",
                    body="All list endpoints enforce cursor pagination, idempotency keys on POST mutations, and RFC 7807 error envelopes.",
                    code_snippet="GET /api/v1/invoices?status=Overdue&limit=25",
                ),
                WikiPage(
                    slug="env-setup",
                    section="Environment setup",
                    title="Local Docker & VisionGate setup",
                    meta_label="v6 · edited by Vignesh R · PostgreSQL 16 & Redis 7",
                    body="Run Postgres 16 + Redis 7 via compose. Seed demo cohorts and GST tax tables using the PeopleSync CLI.",
                    code_snippet="docker compose -f infra/docker/docker-compose.yml up -d postgres redis",
                ),
                WikiPage(
                    slug="finance-playbooks",
                    section="Finance playbooks",
                    title="Month-end GST & TDS close",
                    meta_label="v11 · edited by Finance · 10th & 20th statutory SOP",
                    body="Reconcile GSTR-2B ITC before offsetting CGST/SGST liabilities. Export Tally XML pack for CA Ravi sign-off.",
                    code_snippet="GET /api/v1/finance/gst/export",
                ),
            ]
        )
        changed = True

    if (await db.scalar(select(Account).where(Account.account_type == "EXPENSE"))) is None:
        db.add(Account(name="Operating Expenses", account_type="EXPENSE", balance=Decimal("0.00")))
        changed = True

    if (await db.scalar(select(BankStatementLine))) is None:
        db.add_all(
            [
                BankStatementLine(
                    txn_date="Dec 04",
                    narration="UPI · COXBIT",
                    utr_reference="UPI4339102831",
                    amount=Decimal("425000.00"),
                    direction="INFLOW",
                    matched_reference="INV-2026-0138",
                    status="Paid",
                ),
                BankStatementLine(
                    txn_date="Dec 07",
                    narration="NEFT · OCI",
                    utr_reference="NEFT99021844",
                    amount=Decimal("38200.00"),
                    direction="OUTFLOW",
                    matched_reference="VB-077",
                    status="Pending",
                ),
            ]
        )
        changed = True

    if (await db.scalar(select(RiceFeature))) is None:
        db.add_all(
            [
                RiceFeature(feature_name="Liveness detection v2", reach=900, impact=Decimal("3.0"), confidence=90, effort=Decimal("30.0"), rice_score=81, status="In Progress"),
                RiceFeature(feature_name="Multi-tenant onboarding", reach=400, impact=Decimal("3.0"), confidence=85, effort=Decimal("16.5"), rice_score=62, status="Proposed"),
                RiceFeature(feature_name="Edge ONNX export", reach=250, impact=Decimal("2.0"), confidence=80, effort=Decimal("12.0"), rice_score=33, status="Proposed"),
            ]
        )
        changed = True

    if (await db.scalar(select(RoadmapItem))) is None:
        db.add_all(
            [
                RoadmapItem(version_label="v2.4 · MobileFaceNet tuning", progress_pct=82, health="Green"),
                RoadmapItem(version_label="v2.5 · tenant console", progress_pct=35, health="Amber"),
                RoadmapItem(version_label="v3.0 · edge SDK", progress_pct=8, health="Upcoming"),
            ]
        )
        changed = True

    if (await db.scalar(select(BugReport))) is None:
        db.add_all(
            [
                BugReport(code="BUG-311", title="BUG-311 Face match timeout", project_name="VisionGate", severity="Critical", owner_name="Karthik R", status="Open"),
                BugReport(code="BUG-308", title="BUG-308 PDF footer clipped", project_name="COXBIT", severity="Medium", owner_name="Vignesh R", status="In Progress"),
                BugReport(code="BUG-301", title="BUG-301 Date locale", project_name="SIET LMS", severity="Low", owner_name="Arjun P", status="Done"),
            ]
        )
        changed = True

    if (await db.scalar(select(LeaveType))) is None:
        db.add_all(
            [
                LeaveType(code="CL", name="Casual", annual_quota=12, carry_forward=False, requires_approval=True),
                LeaveType(code="SL", name="Sick", annual_quota=8, carry_forward=False, requires_approval=False),
                LeaveType(code="EL", name="Earned", annual_quota=15, carry_forward=True, requires_approval=True),
                LeaveType(code="CO", name="Comp-Off", annual_quota=5, carry_forward=False, requires_approval=True),
            ]
        )
        changed = True

    if (await db.scalar(select(Holiday))) is None:
        db.add_all(
            [
                Holiday(holiday_date=date(2026, 1, 15), name="Pongal", region="Tamil Nadu"),
                Holiday(holiday_date=date(2026, 4, 14), name="Tamil New Year", region="Tamil Nadu"),
                Holiday(holiday_date=date(2026, 12, 25), name="Christmas", region="All India"),
            ]
        )
        changed = True

    if (await db.scalar(select(AppraisalReview))) is None:
        db.add_all(
            [
                AppraisalReview(employee_name="Divya S", period_label="Q4 2026", self_rating=Decimal("4.2"), self_notes="Delivered GST engine and VisionGate webhooks.", manager_rating=Decimal("4.0"), manager_notes="Consistent reliability.", increment_pct=8, status="Review"),
                AppraisalReview(employee_name="Vignesh R", period_label="Q4 2026", self_rating=Decimal("3.8"), self_notes="Built mobile attendance capture.", manager_rating=Decimal("4.1"), manager_notes="Strong Flutter UI execution.", increment_pct=10, status="Pending"),
            ]
        )
        changed = True

    if (await db.scalar(select(UserPolicyAcceptance))) is None:
        for email, *_ in DEMO_USERS:
            du = await db.scalar(select(User).where(User.email == email))
            if du:
                db.add_all(
                    [
                        UserPolicyAcceptance(user_id=du.id, policy_name="NDA & IP Assignment", signature_hash=f"sig:{du.id[:8]}:nda"),
                        UserPolicyAcceptance(user_id=du.id, policy_name="Code of Conduct", signature_hash=f"sig:{du.id[:8]}:coc"),
                    ]
                )
        changed = True

    if (await db.scalar(select(WebhookDelivery))) is None:
        db.add_all(
            [
                WebhookDelivery(provider="VisionGate API", event_name="Attendance webhook", status="Live", payload_summary="Last sync 2 min"),
                WebhookDelivery(provider="GitHub", event_name="Repos & PRs", status="Live", payload_summary="Synced"),
                WebhookDelivery(provider="Resend SMTP", event_name="Email dispatch", status="Live", payload_summary="Ready"),
                WebhookDelivery(provider="WhatsApp Cloud", event_name="Alerts", status="Pending", payload_summary="Sandbox"),
                WebhookDelivery(provider="Razorpay / UPI", event_name="Payments", status="Live", payload_summary="Active"),
            ]
        )
        changed = True

    if (await db.scalar(select(Contact))) is None:
        accts_by_name = {a.name: a.id for a in (await db.scalars(select(CrmAccount))).all()}
        db.add_all(
            [
                Contact(account_id=accts_by_name.get("COXBIT Technologies"), account_name="COXBIT Technologies", full_name="Senthil Kumar", designation="VP Engineering", email="senthil@coxbit.in", phone="+91 98401 22110", is_primary=True),
                Contact(account_id=accts_by_name.get("SIET Coimbatore"), account_name="SIET Coimbatore", full_name="Dr. Anandhi M", designation="Dean Placements", email="anandhi@siet.ac.in", phone="+91 98942 55320", is_primary=True),
                Contact(account_id=accts_by_name.get("Kongu Precision Pvt Ltd"), account_name="Kongu Precision Pvt Ltd", full_name="Prakash V", designation="Plant Head", email="prakash@konguprecision.in", phone="+91 99440 77881", is_primary=True),
                Contact(account_id=accts_by_name.get("Annapoorna Retail"), account_name="Annapoorna Retail", full_name="Deepak N", designation="IT Director", email="deepak@annapoorna.in", phone="+91 97890 11220", is_primary=True),
            ]
        )
        changed = True

    if (await db.scalar(select(QuotationItem))) is None:
        quotes = (await db.scalars(select(Quotation))).all()
        for q in quotes:
            if q.total_amount == 0:
                q.gst_amount = (q.value_excl_gst * Decimal("0.18")).quantize(Decimal("0.01"))
                q.total_amount = q.value_excl_gst + q.gst_amount
            db.add(
                QuotationItem(
                    quotation_id=q.id,
                    description=f"{q.client_name} Commercial Delivery Scope",
                    sac_code="998314",
                    qty=Decimal("1.00"),
                    rate=q.value_excl_gst,
                    line_total=q.value_excl_gst,
                )
            )
        changed = True

    kongu_amc = await db.scalar(select(Contract).where(Contract.document_name == "Kongu AMC"))
    if kongu_amc and kongu_amc.expires_on is None:
        kongu_amc.expires_on = date.today() + timedelta(days=20)
        kongu_amc.amc_value_inr = Decimal("600000.00")
        changed = True

    kovai_deal = await db.scalar(select(Deal).where(Deal.title == "Kovai FinTech"))
    if kovai_deal:
        now_utc = datetime.now(UTC)
        last_act = kovai_deal.last_activity_at
        if last_act is None or (now_utc - (last_act.replace(tzinfo=UTC) if last_act.tzinfo is None else last_act)).days < 5:
            kovai_deal.last_activity_at = now_utc - timedelta(days=7)
            changed = True

    existing_forms = {o.form_name for o in (await db.scalars(select(ComplianceObligation))).all()}
    indian_calendar_extras = [
        ("MGT-7 FY26", "FY 25-26", "ROC", "CA", "Nov 28", 11, 28, "Filed", "SRN G4102…", "Filed"),
        ("DIR-3 KYC", "FY 25-26", "ROC", "CS", "Sep 30", 9, 30, "Filed", "SRN AA9812…", "Filed"),
        ("ADT-1 Auditor", "FY 25-26", "ROC", "CA", "Oct 14", 10, 14, "Filed", "SRN T7721…", "Filed"),
        ("TDS 26Q Q3", "Q3 FY26", "TDS", "Finance", "Jan 31", 1, 31, "50 days", "—", "Upcoming"),
        ("Advance Tax Q3", "Q3 FY26", "Tax", "Finance", "Dec 15", 12, 15, "5 days", "—", "Upcoming"),
        ("Advance Tax Q4", "Q4 FY26", "Tax", "Finance", "Mar 15", 3, 15, "93 days", "—", "Upcoming"),
        ("DPIIT / MSME Form I", "H2 FY26", "MSME", "CS", "Apr 30", 4, 30, "Annual", "—", "Upcoming"),
    ]
    for fn, per, cat, own, dl, mn, dd, wl, srn, st in indian_calendar_extras:
        if fn not in existing_forms:
            db.add(
                ComplianceObligation(
                    form_name=fn,
                    period=per,
                    category=cat,
                    owner=own,
                    due_label=dl,
                    month_num=mn,
                    due_day=dd,
                    window_label=wl,
                    srn_arn=srn,
                    status=st,
                )
            )
            changed = True

    if (await db.scalar(select(VaultFile))) is None:
        docs = (await db.scalars(select(LegalDocument))).all()
        for doc in docs:
            db.add(
                VaultFile(
                    folder_id=doc.id,
                    filename=f"{doc.folder_name.lower().replace(' ', '_')}_master.txt",
                    content_type="text/plain",
                    byte_size=128,
                    s3_object_key=f"{doc.s3_key_prefix}{doc.id[:8]}_master.txt",
                    encrypted_payload=encrypt_kyc_value(
                        f"PeopleSync Legal Vault Master Document ({doc.folder_name}): {doc.description}"
                    ),
                    sha256_hash="seeded-vault-sha256",
                    uploaded_by="Vikram Nair",
                )
            )
        changed = True

    if (await db.scalar(select(AssetAssignment))) is None:
        for hw in (await db.scalars(select(HardwareAsset))).all():
            db.add(
                AssetAssignment(
                    asset_id=hw.id,
                    asset_name=hw.asset_name,
                    holder_name=hw.holder_name,
                    assigned_by="IT Admin",
                    condition_notes="Initial onboarding handover",
                    handover_pdf_issued=True,
                    status=hw.status,
                )
            )
        changed = True

    if (await db.scalar(select(SaasLicense))) is None:
        db.add_all(
            [
                SaasLicense(tool_name="GitHub Enterprise", vendor="GitHub", seat_count=12, assigned_to="Engineering", monthly_cost_inr=Decimal("4200.00"), renewal_label="24 days", auto_renew=True),
                SaasLicense(tool_name="Figma Organization", vendor="Figma", seat_count=4, assigned_to="Product Design", monthly_cost_inr=Decimal("3100.00"), renewal_label="18 days", auto_renew=True),
                SaasLicense(tool_name="Google Workspace", vendor="Google", seat_count=16, assigned_to="All Staff", monthly_cost_inr=Decimal("6400.00"), renewal_label="12 days", auto_renew=True),
            ]
        )
        changed = True

    if (await db.scalar(select(WikiRevision))) is None:
        for wp in (await db.scalars(select(WikiPage))).all():
            db.add(
                WikiRevision(
                    wiki_page_id=wp.id,
                    version_num=wp.version_num or 1,
                    title=wp.title,
                    body=wp.body,
                    code_snippet=wp.code_snippet,
                    edited_by="Karthik R",
                    change_summary="Initial baseline revision",
                )
            )
        changed = True

    if (await db.scalar(select(BrandAsset))) is None:
        db.add_all(
            [
                BrandAsset(asset_name="PeopleSync Logo Mark", category="Logo", format_label="SVG", description="Primary vector monogram + wordmark", hex_or_meta="#3F3BD6 · Vector", download_content='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 40"><rect width="40" height="40" rx="10" fill="#3F3BD6"/><text x="13" y="27" fill="#fff" font-size="22" font-family="sans-serif" font-weight="bold">P</text><text x="50" y="26" fill="#17181C" font-size="16" font-family="sans-serif" font-weight="bold">PeopleSync</text></svg>', mime_type="image/svg+xml", file_size_label="2 KB"),
                BrandAsset(asset_name="UI Design Tokens", category="Color Palette", format_label="JSON", description="Light/Dark CSS token export", hex_or_meta="#3F3BD6 / #17B6A0", download_content='{"brand":{"accent":"#3F3BD6","teal":"#17B6A0","ink":"#17181C","paper":"#F6F5F1","amber":"#E2A43B"}}', mime_type="application/json", file_size_label="1 KB"),
                BrandAsset(asset_name="Official Letterhead Spec", category="Template", format_label="TXT", description="CIN/GSTIN corporate header template", hex_or_meta="A4 · Print Ready", download_content="Nuvam Infotech Private Limited | PeopleSync\nCoimbatore, Tamil Nadu\nCIN: U72900TZ2024PTC041200 | GSTIN: 33AAFCN9912K1Z5\n", mime_type="text/plain", file_size_label="1 KB"),
                BrandAsset(asset_name="Email Signature Kit", category="Template", format_label="HTML", description="Standardized team HTML signature", hex_or_meta="600px · Responsive", download_content='<div style="font-family:sans-serif"><b>Team Member</b><br/>PeopleSync · Nuvam Infotech</div>', mime_type="text/html", file_size_label="1 KB"),
            ]
        )
        changed = True

    if (await db.scalar(select(BackupSnapshot))) is None:
        db.add(
            BackupSnapshot(
                engine="postgresql",
                artifact_path="vault/backups/peoplesync-baseline.sql.enc",
                size_bytes=482304,
                sha256_checksum="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                restore_verified=True,
                tables_verified=42,
                rpo_target="< 24h",
                status="Verified",
                triggered_by="Scheduled 02:00 IST",
            )
        )
        changed = True

    if changed:
        await db.commit()


async def seed_database(db: AsyncSession) -> None:
    """Populate initial roles, permissions, users, and domain records if empty."""
    existing_user = await db.scalar(select(User))
    if existing_user is not None:
        await _sync_existing_seed_records(db)
        return

    # 1. Roles, Permissions & Users
    for role_name, levels in DEFAULT_RBAC_MATRIX.items():
        display = dict((u[2], u[3]) for u in DEMO_USERS).get(role_name, role_name)
        db.add(
            Role(
                name=role_name,
                display_name=display,
                description=f"Built-in {display} permission profile",
                is_system=True,
                created_by="System",
            )
        )
        for idx, lvl in enumerate(levels, start=1):
            db.add(
                RolePermission(
                    role_name=role_name,
                    module_id=idx,
                    module_name=MODULE_NAMES[idx - 1],
                    access_level=lvl,
                )
            )

    founder_user = None
    for email, full_name, role_name, _, unique_pw in DEMO_USERS:
        u = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password(unique_pw),
            role_name=role_name,
            mfa_enabled=False,
            status="Active",
        )
        db.add(u)
        if role_name == "Founder":
            founder_user = u
    await db.flush()

    db.add_all(
        [
            AutomationRule(
                name="Overdue invoice auto-reminder",
                trigger_event="Invoice becomes overdue",
                condition_expr="Overdue > 7 days",
                action_expr="Email client + notify Founder",
            ),
            NotificationItem(title="GSTR-3B due in 14 days", category="Compliance", module_id=7, tab_index=3),
            NotificationItem(title="Overdue AR crossed 15 days", category="Finance", module_id=2, tab_index=1),
            NotificationItem(title="UAT 3.2 awaiting sign-off", category="Projects", module_id=6, tab_index=5),
            NotificationItem(title="SSL api.peoplesync.in expires in 9 days", category="IT", module_id=8, tab_index=3),
            NotificationItem(title="Disk 88% on GPU Node 1", category="IT", module_id=8, tab_index=1),
            WebhookDelivery(provider="VisionGate API", event_name="Attendance webhook", status="Live", payload_summary="Last sync 2 min"),
            WebhookDelivery(provider="GitHub", event_name="Repos & PRs", status="Live", payload_summary="Synced"),
            WebhookDelivery(provider="Resend SMTP", event_name="Email dispatch", status="Live", payload_summary="Ready"),
            WebhookDelivery(provider="WhatsApp Cloud", event_name="Alerts", status="Pending", payload_summary="Sandbox"),
            WebhookDelivery(provider="Razorpay / UPI", event_name="Payments", status="Live", payload_summary="Active"),
        ]
    )

    # 2. Finance
    db.add_all(
        [
            Account(name="HDFC Current", account_type="BANK", balance=Decimal("3120000.00")),
            Account(name="ICICI Operating", account_type="BANK", balance=Decimal("1480000.00")),
            Account(name="Grant Escrow", account_type="ESCROW", balance=Decimal("3100000.00")),
            Account(name="Petty Cash", account_type="CASH", balance=Decimal("42000.00")),
            Account(name="Accounts Receivable", account_type="AR", balance=Decimal("2290000.00")),
            Account(name="Service Revenue", account_type="REVENUE", balance=Decimal("19400000.00")),
            Account(name="Operating Expenses", account_type="EXPENSE", balance=Decimal("0.00")),
            Account(name="Operating Expenses", account_type="EXPENSE", balance=Decimal("0.00")),
            Invoice(
                invoice_number="INV-2026-0138",
                client_name="COXBIT Technologies",
                client_gstin="33AAFCC1234K1Z2",
                supply_type="INTRA",
                subtotal=Decimal("360169.49"),
                cgst=Decimal("32415.25"),
                sgst=Decimal("32415.26"),
                igst=Decimal("0.00"),
                total_amount=Decimal("425000.00"),
                tds_amount=Decimal("36016.95"),
                net_receivable=Decimal("388983.05"),
                due_date="Dec 18",
                status="Paid",
            ),
            Invoice(
                invoice_number="INV-2026-0140",
                client_name="SIET Coimbatore",
                client_gstin="33AAATS5678M1Z9",
                supply_type="INTRA",
                subtotal=Decimal("152542.37"),
                cgst=Decimal("13728.81"),
                sgst=Decimal("13728.82"),
                igst=Decimal("0.00"),
                total_amount=Decimal("180000.00"),
                tds_amount=Decimal("15254.24"),
                net_receivable=Decimal("164745.76"),
                due_date="Dec 02",
                status="Overdue",
            ),
            Invoice(
                invoice_number="INV-2026-0141",
                client_name="Kongu Precision Pvt Ltd",
                client_gstin="33AABCK9012P1ZQ",
                supply_type="INTRA",
                subtotal=Decimal("569491.53"),
                cgst=Decimal("51254.24"),
                sgst=Decimal("51254.23"),
                igst=Decimal("0.00"),
                total_amount=Decimal("672000.00"),
                tds_amount=Decimal("56949.15"),
                net_receivable=Decimal("615050.85"),
                due_date="Dec 26",
                status="Sent",
            ),
            Invoice(
                invoice_number="INV-2026-0142",
                client_name="Annapoorna Retail",
                client_gstin="33AAGFA3456R1Z7",
                supply_type="INTRA",
                subtotal=Decimal("250423.73"),
                cgst=Decimal("22538.14"),
                sgst=Decimal("22538.13"),
                igst=Decimal("0.00"),
                total_amount=Decimal("295500.00"),
                tds_amount=Decimal("25042.37"),
                net_receivable=Decimal("270457.63"),
                due_date="Nov 21",
                status="Overdue",
            ),
            Invoice(
                invoice_number="INV-2026-0143",
                client_name="COXBIT Technologies",
                client_gstin="33AAFCC1234K1Z2",
                supply_type="INTRA",
                subtotal=Decimal("411016.95"),
                cgst=Decimal("36991.53"),
                sgst=Decimal("36991.52"),
                igst=Decimal("0.00"),
                total_amount=Decimal("485000.00"),
                tds_amount=Decimal("41101.70"),
                net_receivable=Decimal("443898.30"),
                due_date="Jan 05",
                status="Draft",
            ),
            Expense(
                reference="EXP-2291",
                expense_type="CLAIM",
                category="Cloud credits top-up",
                submitted_by="Divya S",
                cost_center="VisionGate",
                amount=Decimal("18400.00"),
                status="Pending",
            ),
            Expense(
                reference="VB-077",
                expense_type="VENDOR_BILL",
                category="Cloud & hosting",
                submitted_by="Oracle Cloud",
                cost_center="VisionGate",
                amount=Decimal("38200.00"),
                vendor_gstin="29AABCO1234F1Z5",
                input_gst_amount=Decimal("6876.00"),
                has_tax_invoice=True,
                status="Pending",
            ),
            Expense(
                reference="VB-078",
                expense_type="VENDOR_BILL",
                category="Design retainer",
                submitted_by="Freelance designer",
                cost_center="COXBIT Portal",
                amount=Decimal("45000.00"),
                tds_deducted=Decimal("4500.00"),
                input_gst_amount=Decimal("8100.00"),
                has_tax_invoice=False,
                payout_status="NEFT_Queued",
                status="Approved",
            ),
            GrantLedger(
                grant_name="EDII-TN IVP",
                budget_head="Equipment",
                allocated_amount=Decimal("2000000.00"),
                utilized_amount=Decimal("1640000.00"),
                health="Amber",
            ),
            GrantLedger(
                grant_name="EDII-TN IVP",
                budget_head="Manpower",
                allocated_amount=Decimal("1800000.00"),
                utilized_amount=Decimal("1152000.00"),
                health="Green",
            ),
            GrantLedger(
                grant_name="EDII-TN IVP",
                budget_head="Cloud",
                allocated_amount=Decimal("700000.00"),
                utilized_amount=Decimal("336000.00"),
                health="Green",
            ),
            GrantLedger(
                grant_name="EDII-TN IVP",
                budget_head="Consumables",
                allocated_amount=Decimal("500000.00"),
                utilized_amount=Decimal("100000.00"),
                health="Green",
            ),
        ]
    )

    pr_run = PayrollRun(period_label="Dec 2026", total_payout=Decimal("70400.00"), status="Draft")
    db.add(pr_run)
    await db.flush()
    db.add_all(
        [
            Payslip(
                payroll_run_id=pr_run.id,
                recipient_name="Divya S",
                recipient_type="Staff",
                payable_days=30,
                lop_days=0,
                gross_pay=Decimal("68000.00"),
                pf_deduction=Decimal("1800.00"),
                pt_deduction=Decimal("200.00"),
                tds_deduction=Decimal("3600.00"),
                net_pay=Decimal("62400.00"),
                status="Draft",
            ),
            Payslip(
                payroll_run_id=pr_run.id,
                recipient_name="Aarav Menon",
                recipient_type="Intern",
                payable_days=26,
                gross_pay=Decimal("8000.00"),
                net_pay=Decimal("8000.00"),
                status="Draft",
            ),
        ]
    )
    db.add_all(
        [
            BankStatementLine(
                txn_date="Dec 04",
                narration="UPI · COXBIT",
                utr_reference="UPI4339102831",
                amount=Decimal("425000.00"),
                direction="INFLOW",
                matched_reference="INV-2026-0138",
                status="Paid",
            ),
            BankStatementLine(
                txn_date="Dec 07",
                narration="NEFT · OCI",
                utr_reference="NEFT99021844",
                amount=Decimal("38200.00"),
                direction="OUTFLOW",
                matched_reference="VB-077",
                status="Pending",
            ),
        ]
    )

    # 3. Projects
    p_vg = Project(
        name="VisionGate v2.4",
        project_type="INTERNAL_PRODUCT",
        lead_name="Karthik R",
        budget_burn_pct=82,
        health="Green",
    )
    p_cox = Project(
        name="COXBIT Portal",
        project_type="CLIENT",
        client_name="COXBIT Technologies",
        lead_name="Meena K",
        budget_burn_pct=91,
        health="Amber",
    )
    db.add_all(
        [
            p_vg,
            p_cox,
            Project(
                name="SIET LMS",
                project_type="CLIENT",
                client_name="SIET Coimbatore",
                lead_name="Arjun P",
                budget_burn_pct=64,
                health="Green",
            ),
            Project(
                name="Kongu Quality App",
                project_type="CLIENT",
                client_name="Kongu Precision Pvt Ltd",
                lead_name="Karthik R",
                budget_burn_pct=88,
                health="Red",
            ),
            Project(
                name="PeopleSync Attend (Flutter)",
                project_type="INTERNAL_PRODUCT",
                lead_name="Lakshmi N",
                budget_burn_pct=47,
                health="Green",
            ),
            Sprint(name="Sprint 24", date_range="Dec 01–14", status="Active"),
            Task(code="NOS-151", title="Report export", stage="Backlog", story_points=3),
            Task(code="NOS-149", title="Rate limiting", stage="Ready", story_points=5),
            Task(code="NOS-142", title="Webhook retry", stage="In Progress", story_points=5, priority="High"),
            Task(code="NOS-146", title="Intern task sync", stage="In Progress", story_points=3, assignee_name="Aarav Menon"),
            Task(code="NOS-139", title="Cert PDF", stage="Code Review", story_points=2),
            Task(code="NOS-137", title="Leave overlap warn", stage="QA", story_points=3),
            Task(code="NOS-130", title="GST rounding", stage="Done", story_points=2),
            Task(code="NOS-133", title="Audit diff", stage="Done", story_points=5),
            TimeLog(task_code="NOS-142", user_name="Divya S", hours=Decimal("7.00"), billable=True),
            TimeLog(task_code="COXBIT API review", user_name="Karthik Raja", hours=Decimal("9.50"), billable=True),
            TimeLog(task_code="Stand-ups & ceremonies", user_name="Divya S", hours=Decimal("2.50"), billable=False),
            Release(version="v2.4.1", project_name="VisionGate v2.4", environment="Production", release_date="Dec 03", uat_status="Signed", status="Live", rollback_plan="Revert container tag v2.4.0"),
            Release(version="v2.5.0-rc", project_name="COXBIT Portal", environment="Staging", release_date="Dec 05", uat_status="—", status="In Progress", rollback_plan="Restore DB snapshot + tag v2.4.1"),
            RiceFeature(feature_name="Liveness detection v2", reach=900, impact=Decimal("3.0"), confidence=90, effort=Decimal("30.0"), rice_score=81, status="In Progress"),
            RiceFeature(feature_name="Multi-tenant onboarding", reach=400, impact=Decimal("3.0"), confidence=85, effort=Decimal("16.5"), rice_score=62, status="Proposed"),
            RiceFeature(feature_name="Edge ONNX export", reach=250, impact=Decimal("2.0"), confidence=80, effort=Decimal("12.0"), rice_score=33, status="Proposed"),
            RoadmapItem(version_label="v2.4 · MobileFaceNet tuning", progress_pct=82, health="Green"),
            RoadmapItem(version_label="v2.5 · tenant console", progress_pct=35, health="Amber"),
            RoadmapItem(version_label="v3.0 · edge SDK", progress_pct=8, health="Upcoming"),
            BugReport(code="BUG-311", title="BUG-311 Face match timeout", project_name="VisionGate", severity="Critical", owner_name="Karthik R", status="Open"),
            BugReport(code="BUG-308", title="BUG-308 PDF footer clipped", project_name="COXBIT", severity="Medium", owner_name="Vignesh R", status="In Progress"),
            BugReport(code="BUG-301", title="BUG-301 Date locale", project_name="SIET LMS", severity="Low", owner_name="Arjun P", status="Done"),
            TaskComment(task_code="NOS-142", author_name="Karthik Raja", body="Exponential backoff retry verified on webhook queue."),
        ]
    )
    await db.flush()
    db.add_all(
        [
            Milestone(project_id=p_cox.id, title="M1 Discovery & design", amount=Decimal("320000.00"), due_date="Nov 15", status="Done"),
            Milestone(project_id=p_cox.id, title="M2 Core API", amount=Decimal("425000.00"), due_date="Dec 20", status="In Progress"),
            ChangeRequest(code="CR-04", project_id=p_cox.id, description="Add SSO login", extra_cost=Decimal("60000.00"), status="Approved"),
            ChangeRequest(code="CR-05", project_id=p_cox.id, description="Bulk export", extra_cost=Decimal("35000.00"), status="Pending"),
        ]
    )

    # 4. Internships
    today = date.today()
    a_aarav = Applicant(full_name="Aarav Menon", college_track="CBE Tech · Full-Stack", stage="Interview", github_url="https://github.com/aarav-menon")
    db.add_all(
        [
            Cohort(code="W25", name="Winter W25 (ends soon)", progress_pct=88, end_date=today + timedelta(days=10), status="Active"),
            Cohort(code="S26", name="Summer S26", progress_pct=100, end_date=today - timedelta(days=30), status="Done"),
            Cohort(code="W26", name="Winter W26", progress_pct=12, end_date=today + timedelta(days=75), status="Active"),
            Applicant(full_name="Sanjay Kumar", college_track="CIT · Flutter", stage="Applied"),
            Applicant(full_name="Harini S", college_track="PSG Tech · AI/CV", stage="Applied"),
            Applicant(full_name="Priya D", college_track="KCT · Full-Stack", stage="Screened"),
            Applicant(full_name="Irfan M", college_track="Amrita · Cloud", stage="Tech Task"),
            a_aarav,
            Applicant(full_name="Lakshmi V", college_track="NIT Trichy · AI/CV", stage="Offered", badge="Offered"),
            Applicant(full_name="Vikram S", college_track="SRM · Flutter", stage="Joined", badge="Joined"),
            Intern(
                full_name="Aarav Menon",
                track="Full-Stack",
                mentor_name="Karthik R",
                duration_label="3 mo",
                monthly_stipend=Decimal("8000.00"),
                github_handle="@aarav-menon",
                noc_uploaded=True,
                noc_document_key="noc/aarav-menon-cbe.pdf",
                offer_letter_signed=True,
                nda_signed=True,
                end_date=today + timedelta(days=10),
                status="Active",
            ),
            Intern(
                full_name="Harini S",
                track="AI/CV",
                mentor_name="Lakshmi N",
                duration_label="6 mo",
                monthly_stipend=Decimal("10000.00"),
                github_handle="@harini-ai",
                noc_uploaded=False,
                offer_letter_signed=True,
                nda_signed=False,
                end_date=today + timedelta(days=45),
                status="Active",
            ),
            Intern(
                full_name="Vikram S",
                track="Flutter",
                mentor_name="Arjun P",
                duration_label="3 mo",
                monthly_stipend=Decimal("0.00"),
                github_handle="@vikram-flutter",
                noc_uploaded=True,
                noc_document_key="noc/vikram-srm.pdf",
                offer_letter_signed=True,
                nda_signed=True,
                status="Active",
            ),
            InternStandup(intern_name="Aarav Menon", summary="Done: sync API · Tomorrow: tests · Blockers: none"),
            InternStandup(intern_name="Harini S", summary="Done: model eval · Blockers: GPU queue"),
            MentorReview(intern_name="Aarav Menon", mentor_name="Karthik Raja", code_quality=3, punctuality=4, problem_solving=3, ownership=3, ppo_score_pct=65, eligibility="Review", notes="Baseline W2 evaluation"),
            MentorReview(intern_name="Aarav Menon", mentor_name="Karthik Raja", code_quality=4, punctuality=5, problem_solving=4, ownership=4, ppo_score_pct=85, eligibility="PPO Ready", notes="Strong delivery velocity"),
            MentorReview(intern_name="Harini S", mentor_name="Lakshmi N", code_quality=4, punctuality=4, problem_solving=4, ownership=3, ppo_score_pct=75, eligibility="Review", notes="Consistent AI model benchmarking"),
        ]
    )
    await db.flush()
    db.add(
        InterviewScorecard(
            applicant_id=a_aarav.id,
            interviewer_name="Karthik Raja",
            technical_score=5,
            problem_solving_score=4,
            communication_score=4,
            recommendation="Strong Hire",
            notes="Solid FastAPI and TypeScript skills; clean PR sample.",
        )
    )
    db.add_all(
        [
            Certificate(cert_verification_code="NV-CRT-2026-0098", intern_name="Aarav Menon", track="Full-Stack", cert_type="Completion", status="Queued"),
            Certificate(cert_verification_code="NV-CRT-2026-0091", intern_name="Meera K", track="AI/CV", cert_type="LoR", status="Issued"),
            Certificate(cert_verification_code="NV-CRT-2026-0088", intern_name="Rohit P", track="Flutter", cert_type="Completion", status="Issued"),
        ]
    )

    # 5. HRMS
    users_seeded = (await db.scalars(select(User))).all()
    for su in users_seeded:
        db.add_all(
            [
                UserPolicyAcceptance(user_id=su.id, policy_name="NDA & IP Assignment", signature_hash=f"sig:{su.id[:8]}:nda"),
                UserPolicyAcceptance(user_id=su.id, policy_name="Code of Conduct", signature_hash=f"sig:{su.id[:8]}:coc"),
            ]
        )

    db.add_all(
        [
            EmployeeProfile(
                full_name="Vikram Nair",
                email="founder@nuvam.in",
                title="Founder & Director",
                department="Leadership",
                reports_to="Board",
                pan_encrypted=encrypt_kyc_value("ABCPN1234K"),
                aadhaar_encrypted=encrypt_kyc_value("432198761234"),
                pan_masked=mask_pan("ABCPN1234K"),
                aadhaar_masked=mask_aadhaar("432198761234"),
                compensation_history=[{"date": "Jan 2025", "ctc": "₹18.0L", "note": "Incorporation"}, {"date": "Apr 2026", "ctc": "₹21.6L", "note": "Annual review"}],
            ),
            EmployeeProfile(
                full_name="Karthik Raja",
                email="lead@nuvam.in",
                title="Tech Lead",
                department="Core Engineering",
                reports_to="Founder",
                pan_encrypted=encrypt_kyc_value("BGHPR9812M"),
                aadhaar_encrypted=encrypt_kyc_value("887766554433"),
                pan_masked=mask_pan("BGHPR9812M"),
                aadhaar_masked=mask_aadhaar("887766554433"),
                compensation_history=[{"date": "Mar 2025", "ctc": "₹12.0L", "note": "Joined"}, {"date": "Apr 2026", "ctc": "₹14.4L", "note": "Tech Lead promotion"}],
            ),
            EmployeeProfile(full_name="Meena Krishnan", email="ops@nuvam.in", title="BD Manager", department="Operations & Growth", reports_to="Founder"),
            EmployeeProfile(
                full_name="Divya S",
                email="divya@nuvam.in",
                title="Full-Stack Engineer",
                department="Core Engineering",
                reports_to="Karthik Raja",
                pan_encrypted=encrypt_kyc_value("DFGPS4521R"),
                aadhaar_encrypted=encrypt_kyc_value("554433229012"),
                pan_masked=mask_pan("DFGPS4521R"),
                aadhaar_masked=mask_aadhaar("554433229012"),
                compensation_history=[{"date": "Jun 2025", "ctc": "₹7.8L", "note": "Joined"}, {"date": "Jul 2026", "ctc": "₹8.2L", "note": "Increment 8%"}],
            ),
            EmployeeProfile(full_name="Vignesh R", title="Flutter Engineer", department="Core Engineering", reports_to="Karthik Raja"),
            EmployeeProfile(full_name="Lakshmi N", title="AI/CV Engineer", department="Core Engineering", reports_to="Karthik Raja"),
            LeaveType(code="CL", name="Casual", annual_quota=12, carry_forward=False, requires_approval=True),
            LeaveType(code="SL", name="Sick", annual_quota=8, carry_forward=False, requires_approval=False),
            LeaveType(code="EL", name="Earned", annual_quota=15, carry_forward=True, requires_approval=True),
            LeaveType(code="CO", name="Comp-Off", annual_quota=5, carry_forward=False, requires_approval=True),
            Holiday(holiday_date=date(2026, 1, 15), name="Pongal", region="Tamil Nadu"),
            Holiday(holiday_date=date(2026, 4, 14), name="Tamil New Year", region="Tamil Nadu"),
            Holiday(holiday_date=date(2026, 12, 25), name="Christmas", region="All India"),
            AttendanceLog(user_id="emp-divya", employee_name="Divya S", source="VISIONGATE", mode_detail="Office · face + geofence verified", checkin_time="09:02", verification_payload={"confidence": 0.99, "bssid_verified": True}),
            AttendanceLog(user_id="emp-vignesh", employee_name="Vignesh R", source="MOBILE_GEO", mode_detail="Remote · mobile geo", checkin_time="09:15"),
            AttendanceLog(user_id="emp-meena", employee_name="Meena K", source="MOBILE_GEO", mode_detail="Field · client site", checkin_time="09:40"),
            LeaveRequest(reference="LV-0412", employee_name="Vignesh R", leave_type="Casual", days=3, date_label="Dec 12–14", project_team="Core Engineering", status="Pending"),
            OKR(
                objective="Ship VisionGate 2.5",
                owner_name="Karthik Raja",
                key_results=[
                    {"title": "Reduce liveness false-rejects < 1.2%", "progress_pct": 70},
                    {"title": "Multi-tenant console GA", "progress_pct": 46},
                ],
                progress_pct=58,
                status="Amber",
            ),
            OKR(
                objective="Onboard 3 B2B clients",
                owner_name="Meena Krishnan",
                key_results=[
                    {"title": "Close 3 annual contracts", "progress_pct": 66},
                    {"title": "Client Portal UAT sign-off", "progress_pct": 66},
                ],
                progress_pct=66,
                status="Green",
            ),
            OKR(
                objective="Close grant tranche 2",
                owner_name="Vikram Nair",
                key_results=[{"title": "Submit EDII-TN Utilization Certificate", "progress_pct": 60}],
                progress_pct=60,
                status="Green",
            ),
            AppraisalReview(employee_name="Divya S", period_label="Q4 2026", self_rating=Decimal("4.2"), self_notes="Delivered GST engine and VisionGate webhooks.", manager_rating=Decimal("4.0"), manager_notes="Consistent reliability.", increment_pct=8, status="Review"),
            AppraisalReview(employee_name="Vignesh R", period_label="Q4 2026", self_rating=Decimal("3.8"), self_notes="Built mobile attendance capture.", manager_rating=Decimal("4.1"), manager_notes="Strong Flutter UI execution.", increment_pct=10, status="Pending"),
            PolicyAcknowledgment(policy_name="NDA & IP Assignment", ack_pct=100, status="Signed"),
            PolicyAcknowledgment(policy_name="Code of Conduct", ack_pct=100, status="Signed"),
            PolicyAcknowledgment(policy_name="POSH", ack_pct=89, status="Pending"),
            PolicyAcknowledgment(policy_name="InfoSec", ack_pct=83, status="Pending"),
        ]
    )

    # 6. CRM
    acct_coxbit = CrmAccount(name="COXBIT Technologies", gstin="33AAFCC1234K1Z2", active_projects=2, total_billed="₹32.4L", open_tickets=1)
    acct_siet = CrmAccount(name="SIET Coimbatore", gstin="33AAATS5678M1Z9", active_projects=1, total_billed="₹11.0L", open_tickets=0)
    acct_kongu = CrmAccount(name="Kongu Precision Pvt Ltd", gstin="33AABCK9012P1ZQ", active_projects=1, total_billed="₹9.6L", open_tickets=2)
    acct_anna = CrmAccount(name="Annapoorna Retail", gstin="33AAGFA3456R1Z7", active_projects=1, total_billed="₹5.9L", open_tickets=0)
    db.add_all([acct_coxbit, acct_siet, acct_kongu, acct_anna])
    await db.flush()

    q_psg_v3 = Quotation(quote_code="Q-2026-031 v3", client_name="PSG Incubator", version=3, supply_type="INTRA", value_excl_gst=Decimal("1420000.00"), gst_amount=Decimal("255600.00"), total_amount=Decimal("1675600.00"), created_label="Dec 04", status="Review")
    q_psg_v2 = Quotation(quote_code="Q-2026-031 v2", client_name="PSG Incubator", version=2, supply_type="INTRA", value_excl_gst=Decimal("1600000.00"), gst_amount=Decimal("288000.00"), total_amount=Decimal("1888000.00"), created_label="Nov 28", status="Rejected")
    q_anna_v1 = Quotation(quote_code="Q-2026-029 v1", client_name="Annapoorna Retail", version=1, supply_type="INTRA", value_excl_gst=Decimal("900000.00"), gst_amount=Decimal("162000.00"), total_amount=Decimal("1062000.00"), created_label="Nov 19", status="Sent")
    db.add_all([q_psg_v3, q_psg_v2, q_anna_v1])
    await db.flush()

    stale_ts = datetime.now(UTC) - timedelta(days=7)
    db.add_all(
        [
            Contact(account_id=acct_coxbit.id, account_name="COXBIT Technologies", full_name="Senthil Kumar", designation="VP Engineering", email="senthil@coxbit.in", phone="+91 98401 22110", is_primary=True),
            Contact(account_id=acct_siet.id, account_name="SIET Coimbatore", full_name="Dr. Anandhi M", designation="Dean Placements", email="anandhi@siet.ac.in", phone="+91 98942 55320", is_primary=True),
            Contact(account_id=acct_kongu.id, account_name="Kongu Precision Pvt Ltd", full_name="Prakash V", designation="Plant Head", email="prakash@konguprecision.in", phone="+91 99440 77881", is_primary=True),
            Contact(account_id=acct_anna.id, account_name="Annapoorna Retail", full_name="Deepak N", designation="IT Director", email="deepak@annapoorna.in", phone="+91 97890 11220", is_primary=True),
            Deal(title="Chennai Smart Infra", account_name="Chennai Smart Infra", value_inr=Decimal("800000.00"), meta_label="₹8L · Apollo", stage="New Lead", probability_pct=20, source="Apollo"),
            Deal(title="TextileCo Erode", account_name="TextileCo Erode", value_inr=Decimal("500000.00"), meta_label="₹5L · LinkedIn", stage="New Lead", probability_pct=25, source="LinkedIn"),
            Deal(title="Kovai FinTech", account_name="Kovai FinTech", value_inr=Decimal("1200000.00"), meta_label="₹12L · 35%", stage="Contacted", probability_pct=35, source="Outbound", last_activity_at=stale_ts),
            Deal(title="Kongu Precision AMC", account_name="Kongu Precision Pvt Ltd", value_inr=Decimal("600000.00"), meta_label="₹6L · 50%", stage="Discovery", probability_pct=50, source="Outbound"),
            Deal(title="PSG Incubator LMS", account_name="PSG Incubator", value_inr=Decimal("1420000.00"), meta_label="₹14.2L · 70%", stage="Proposal Sent", probability_pct=70, badge="Sent"),
            Deal(title="Annapoorna Retail v2", account_name="Annapoorna Retail", value_inr=Decimal("900000.00"), meta_label="₹9L · 85%", stage="Negotiation", probability_pct=85, badge="Negotiation"),
            Deal(title="COXBIT Phase 3", account_name="COXBIT Technologies", value_inr=Decimal("1800000.00"), meta_label="₹18L", stage="Won", probability_pct=100, badge="Won"),
            QuotationItem(quotation_id=q_psg_v3.id, description="LMS Core Platform & Cohort Workflow", sac_code="998314", qty=Decimal("284.00"), rate=Decimal("5000.00"), line_total=Decimal("1420000.00")),
            QuotationItem(quotation_id=q_psg_v2.id, description="LMS Core Platform (Full Scope)", sac_code="998314", qty=Decimal("320.00"), rate=Decimal("5000.00"), line_total=Decimal("1600000.00")),
            QuotationItem(quotation_id=q_anna_v1.id, description="POS Integration & Analytics Suite", sac_code="998314", qty=Decimal("180.00"), rate=Decimal("5000.00"), line_total=Decimal("900000.00")),
            Contract(document_name="COXBIT MSA", counterparty="COXBIT", contract_type="MSA", expires_label="Mar 2028", expires_on=date(2028, 3, 31), amc_value_inr=Decimal("1800000.00"), status="Signed"),
            Contract(document_name="SIET MoA", counterparty="SIET", contract_type="MoA", expires_label="Jun 2027", expires_on=date(2027, 6, 30), amc_value_inr=Decimal("800000.00"), status="Signed"),
            Contract(document_name="Kongu AMC", counterparty="Kongu Precision", contract_type="AMC", expires_label="Jan 04", expires_on=date.today() + timedelta(days=20), amc_value_inr=Decimal("600000.00"), status="Expiring"),
            Contract(document_name="PSG NDA", counterparty="PSG Incubator", contract_type="Mutual NDA", expires_label="—", status="Pending"),
            InteractionLog(actor_name="Meena K", account_name="Kongu Precision", summary="Discovery call: scope for QC mobile app", date_label="Dec 01"),
            InteractionLog(actor_name="Karthik R", account_name="Kongu Precision", summary="Demo feedback: add offline capture", date_label="Dec 03"),
            InteractionLog(actor_name="Meena K", account_name="Kongu Precision", summary="Negotiation on AMC pricing", date_label="Dec 05"),
        ]
    )

    # 7. Compliance & Grants
    kp_siet = KnowledgePartner(partner_name="SIET Coimbatore", partner_type="College", contact_person="Principal · Dr Ramesh", validity="Jun 2027", bank_account_masked="XXXX7120", ifsc_code="SBIN0004123", cancelled_cheque_key="vault/kyc/siet_cheque.pdf", cancelled_cheque_verified=True, status="Active")
    kp_psg = KnowledgePartner(partner_name="PSG Incubator", partner_type="Incubator", contact_person="Coordinator", validity="Mar 2027", bank_account_masked="XXXX8841", ifsc_code="ICIC0001022", cancelled_cheque_key="vault/kyc/psg_cheque.pdf", cancelled_cheque_verified=True, status="Active")
    kp_amrita = KnowledgePartner(partner_name="Amrita Labs", partner_type="Research lab", contact_person="Dean R&D", validity="Draft MoU", status="Pending")
    ld_inc = LegalDocument(folder_name="Incorporation", description="COI · MOA / AOA", file_count=6, s3_key_prefix="legal/incorporation/")
    ld_tax = LegalDocument(folder_name="Tax", description="PAN · TAN · GST", file_count=5, s3_key_prefix="legal/tax/")
    ld_ip = LegalDocument(folder_name="IP & Trademarks", description="Filings", file_count=3, s3_key_prefix="legal/ip/")
    ld_dev = LegalDocument(folder_name="Developer Accounts", description="Apple · Google", file_count=4, s3_key_prefix="legal/dev/")
    db.add_all([kp_siet, kp_psg, kp_amrita, ld_inc, ld_tax, ld_ip, ld_dev])
    await db.flush()

    db.add_all(
        [
            Grant(name="EDII-TN IVP", scheme_code="EDII-TN-IVP", sanctioned_amount=Decimal("5000000.00"), received_amount=Decimal("3000000.00"), company_match_pct=10, knowledge_partner_id=kp_siet.id, status_detail="Received ₹30.0L", status="Active"),
            Grant(name="StartupTN Seed", scheme_code="TANSEED-4", sanctioned_amount=Decimal("1000000.00"), received_amount=Decimal("0.00"), company_match_pct=0, knowledge_partner_id=kp_psg.id, status_detail="Applied", status="Review"),
            Grant(name="MSME Champions", scheme_code="MSME-CHAMP", sanctioned_amount=Decimal("250000.00"), received_amount=Decimal("250000.00"), company_match_pct=15, status_detail="Received 100%", status="Done"),
            GrantTranche(grant_name="EDII-TN IVP", tranche_label="Tranche 1 · advance", progress_pct=100, tracking_id="EE123450011IN", dispatched_label="Sep 12", uc_uploaded=True, soe_uploaded=True, audit_report_uploaded=True, status="Done"),
            GrantTranche(grant_name="EDII-TN IVP", tranche_label="Tranche 2 · mid-term", progress_pct=60, tracking_id="EE123456789IN", dispatched_label="Dec 03", uc_uploaded=True, soe_uploaded=True, audit_report_uploaded=True, status="In Progress"),
            GrantTranche(grant_name="EDII-TN IVP", tranche_label="Tranche 3 · final + UC", progress_pct=0, tracking_id="—", dispatched_label="—", uc_uploaded=False, soe_uploaded=False, audit_report_uploaded=False, status="Upcoming"),
            ComplianceObligation(form_name="Advance Tax Q3", period="Q3 FY26", category="Tax", owner="Finance", due_label="Dec 15", month_num=12, due_day=15, window_label="3 days", status="Upcoming"),
            ComplianceObligation(form_name="GSTR-3B Nov", period="Nov 2026", category="GST", owner="CA", due_label="Dec 20", month_num=12, due_day=20, window_label="8 days", status="Upcoming"),
            ComplianceObligation(form_name="GSTR-1", period="Nov 2026", category="GST", owner="CA", due_label="Dec 11", month_num=12, due_day=11, window_label="Filed", srn_arn="ARN AA3312…", status="Filed"),
            ComplianceObligation(form_name="TDS 24Q Q3", period="Q3 FY26", category="TDS", owner="Finance", due_label="Jan 31", month_num=1, due_day=31, window_label="50 days", status="Upcoming"),
            ComplianceObligation(form_name="TDS 26Q Q3", period="Q3 FY26", category="TDS", owner="Finance", due_label="Jan 31", month_num=1, due_day=31, window_label="50 days", status="Upcoming"),
            ComplianceObligation(form_name="Advance Tax Q4", period="Q4 FY26", category="Tax", owner="Finance", due_label="Mar 15", month_num=3, due_day=15, window_label="93 days", status="Upcoming"),
            ComplianceObligation(form_name="DPIIT / MSME Form I", period="H2 FY26", category="MSME", owner="CS", due_label="Apr 30", month_num=4, due_day=30, window_label="Annual", status="Upcoming"),
            ComplianceObligation(form_name="DIR-3 KYC", period="FY 25-26", category="ROC", owner="CS", due_label="Sep 30", month_num=9, due_day=30, window_label="Filed", srn_arn="SRN AA9812…", status="Filed"),
            ComplianceObligation(form_name="ADT-1 Auditor", period="FY 25-26", category="ROC", owner="CA", due_label="Oct 14", month_num=10, due_day=14, window_label="Filed", srn_arn="SRN T7721…", status="Filed"),
            ComplianceObligation(form_name="AOC-4 FY26", period="FY 25-26", category="ROC", owner="CA", due_label="Oct 29", month_num=10, due_day=29, window_label="Filed", srn_arn="SRN F4190…", status="Filed"),
            ComplianceObligation(form_name="MGT-7 FY26", period="FY 25-26", category="ROC", owner="CA", due_label="Nov 28", month_num=11, due_day=28, window_label="Filed", srn_arn="SRN G4102…", status="Filed"),
            VaultFile(folder_id=ld_inc.id, filename="certificate_of_incorporation.txt", content_type="text/plain", byte_size=140, s3_object_key="legal/incorporation/coi.txt", encrypted_payload=encrypt_kyc_value("CIN U72900TZ2024PTC041200 · Nuvam Infotech Private Limited"), sha256_hash="coi-sha256", uploaded_by="Vikram Nair"),
            VaultFile(folder_id=ld_tax.id, filename="gst_registration_33.txt", content_type="text/plain", byte_size=110, s3_object_key="legal/tax/gstin.txt", encrypted_payload=encrypt_kyc_value("GSTIN 33AAFCN9912K1Z5 · Tamil Nadu State Jurisdiction"), sha256_hash="gst-sha256", uploaded_by="Finance"),
            VaultFile(folder_id=ld_ip.id, filename="trademark_peoplesync_tm.txt", content_type="text/plain", byte_size=96, s3_object_key="legal/ip/trademark.txt", encrypted_payload=encrypt_kyc_value("Class 42 Software Trademark Application TM-2026-88412"), sha256_hash="tm-sha256", uploaded_by="Vikram Nair"),
            VaultFile(folder_id=ld_dev.id, filename="apple_duns_verification.txt", content_type="text/plain", byte_size=88, s3_object_key="legal/dev/apple_duns.txt", encrypted_payload=encrypt_kyc_value("D-U-N-S Number Verified · Apple Developer Enterprise Team"), sha256_hash="dev-sha256", uploaded_by="Karthik Raja"),
        ]
    )

    # 8. Infra & DevOps
    hw_mac = HardwareAsset(asset_name="NVM-LT-014 MacBook Air", serial_number="C02XK1", holder_name="Rohit P", warranty_until="Jun 2027", status="Active")
    hw_phone = HardwareAsset(asset_name="NVM-PH-003 Test phone", serial_number="R58M2", holder_name="Vignesh R", warranty_until="Mar 2027", status="Active")
    hw_bio = HardwareAsset(asset_name="NVM-BIO-01 Biometric kit", serial_number="VG-0099", holder_name="Office", warranty_until="Dec 2028", status="Active")
    db.add_all([hw_mac, hw_phone, hw_bio])
    await db.flush()

    now_ts = datetime.now(UTC)
    db.add_all(
        [
            AssetAssignment(asset_id=hw_mac.id, asset_name=hw_mac.asset_name, holder_name="Rohit P", assigned_by="Karthik Raja", condition_notes="Laptop + MagSafe charger", handover_pdf_issued=True, status="Active"),
            AssetAssignment(asset_id=hw_phone.id, asset_name=hw_phone.asset_name, holder_name="Vignesh R", assigned_by="Karthik Raja", condition_notes="Android test device", handover_pdf_issued=True, status="Active"),
            AssetAssignment(asset_id=hw_bio.id, asset_name=hw_bio.asset_name, holder_name="Office", assigned_by="Admin", condition_notes="Front door kiosk", handover_pdf_issued=True, status="Active"),
            ServerGpuNode(name="GPU Node 1", specs="RTX 4090 · 24GB VRAM", services="Ollama · InsightFace", gpu_pct=71, disk_pct=88, ram_pct=54, cpu_temp_c=64, last_heartbeat_at=now_ts, status="Critical"),
            ServerGpuNode(name="Workstation WS-2", specs="64GB RAM", services="Docker · CI runner", gpu_pct=20, disk_pct=42, ram_pct=54, cpu_temp_c=45, last_heartbeat_at=now_ts, status="Healthy"),
            CloudResource(resource_name="oci-vm-prod-1", provider="OCI", project_tag="VisionGate", monthly_cost_inr=Decimal("14200.00"), sync_source="OCI Billing API", last_synced_at=now_ts),
            CloudResource(resource_name="render-api", provider="Render", project_tag="COXBIT (billable)", monthly_cost_inr=Decimal("6800.00"), sync_source="Render Billing API", last_synced_at=now_ts),
            DomainSslLicense(item_name="peoplesync.in", vendor="GoDaddy", expires_label="31 days", auto_renew="Active"),
            DomainSslLicense(item_name="SSL · api.peoplesync.in", vendor="Cloudflare", expires_label="9 days", auto_renew="Active"),
            DomainSslLicense(item_name="Apple Developer", vendor="Apple", expires_label="Feb 2027", auto_renew="Pending"),
            SaasLicense(tool_name="GitHub Enterprise", vendor="GitHub", seat_count=12, assigned_to="Engineering", monthly_cost_inr=Decimal("4200.00"), renewal_label="24 days", auto_renew=True),
            SaasLicense(tool_name="Figma Organization", vendor="Figma", seat_count=4, assigned_to="Product Design", monthly_cost_inr=Decimal("3100.00"), renewal_label="18 days", auto_renew=True),
            SaasLicense(tool_name="Google Workspace", vendor="Google", seat_count=16, assigned_to="All Staff", monthly_cost_inr=Decimal("6400.00"), renewal_label="12 days", auto_renew=True),
            SecretMetadata(key_name="DATABASE_URL", environment="prod", owner="Karthik R", last_rotated="38 days", last_rotated_on=date.today() - timedelta(days=38), status="Active"),
            SecretMetadata(key_name="RAZORPAY_KEY", environment="prod", owner="Rohit P", last_rotated="94 days", last_rotated_on=date.today() - timedelta(days=94), status="Expiring"),
            Incident(code="INC-019", service_name="COXBIT Portal", severity="High", mttr_label="42 min", root_cause="DB pool exhaustion", timeline_notes="14:02 Alert triggered -> 14:15 Pool resized -> 14:44 Resolved", action_items="Configure PgBouncer transaction pooling", status="Resolved"),
        ]
    )

    # 9. Knowledge Base
    wp1 = WikiPage(
        slug="coding-standards",
        section="Engineering",
        title="Coding standards",
        version_num=2,
        meta_label="v2 · edited by Karthik R · Version diff",
        body="All FastAPI routes use Pydantic v2 models and async SQLAlchemy sessions. Money is always numeric(14,2).\nEnforce server-side RBAC on every endpoint.",
        code_snippet='@router.post("/invoices")\nasync def create_invoice(body: InvoiceCreateIn): ...',
    )
    wp2 = WikiPage(
        slug="api-guidelines",
        section="Engineering",
        title="API guidelines",
        version_num=1,
        meta_label="v1 · edited by Divya S · REST + Webhook contracts",
        body="All list endpoints enforce cursor pagination, idempotency keys on POST mutations, and RFC 7807 error envelopes.",
        code_snippet="GET /api/v1/invoices?status=Overdue&limit=25",
    )
    wp3 = WikiPage(
        slug="env-setup",
        section="Environment setup",
        title="Local Docker & VisionGate setup",
        version_num=1,
        meta_label="v1 · edited by Vignesh R · PostgreSQL 16 & Redis 7",
        body="Run Postgres 16 + Redis 7 via compose. Seed demo cohorts and GST tax tables using the PeopleSync CLI.",
        code_snippet="docker compose -f infra/docker/docker-compose.yml up -d postgres redis",
    )
    wp4 = WikiPage(
        slug="finance-playbooks",
        section="Finance playbooks",
        title="Month-end GST & TDS close",
        version_num=1,
        meta_label="v1 · edited by Finance · 10th & 20th statutory SOP",
        body="Reconcile GSTR-2B ITC before offsetting CGST/SGST liabilities. Export Tally XML pack for CA Ravi sign-off.",
        code_snippet="GET /api/v1/finance/gst/export",
    )
    db.add_all([wp1, wp2, wp3, wp4])
    await db.flush()

    db.add_all(
        [
            WikiRevision(wiki_page_id=wp1.id, version_num=1, title="Coding standards", body="All FastAPI routes use Pydantic v2 models and async SQLAlchemy sessions. Money is always numeric(14,2).", code_snippet='@router.post("/invoices")\nasync def create_invoice(body: InvoiceCreateIn): ...', edited_by="Karthik R", change_summary="Initial standards"),
            WikiRevision(wiki_page_id=wp1.id, version_num=2, title=wp1.title, body=wp1.body, code_snippet=wp1.code_snippet, edited_by="Karthik R", change_summary="Added mandatory server-side RBAC rule"),
            WikiRevision(wiki_page_id=wp2.id, version_num=1, title=wp2.title, body=wp2.body, code_snippet=wp2.code_snippet, edited_by="Divya S", change_summary="Initial API guide"),
            WikiRevision(wiki_page_id=wp3.id, version_num=1, title=wp3.title, body=wp3.body, code_snippet=wp3.code_snippet, edited_by="Vignesh R", change_summary="Initial setup doc"),
            WikiRevision(wiki_page_id=wp4.id, version_num=1, title=wp4.title, body=wp4.body, code_snippet=wp4.code_snippet, edited_by="Finance", change_summary="Initial GST playbook"),
            SopItem(title="Generate a GST invoice", department="Finance", department_steps="Finance · 7 steps", content_markdown="1. Verify client GSTIN state code.\n2. Select Intra (CGST+SGST) or Inter (IGST).\n3. Add SAC 998314 line items & issue PDF.", read_stats="Read by 2/18", read_confirmations=[{"user_name": "Vikram Nair", "confirmed_at": "2026-12-01"}, {"user_name": "Finance Lead", "confirmed_at": "2026-12-02"}]),
            SopItem(title="Deploy via Cloudflare Tunnel", department="Engineering", department_steps="Delivery · 9 steps", content_markdown="1. Run pytest + Vite production build.\n2. Verify cloudflared tunnel ingress health.\n3. Sign off Release in Module 3.", read_stats="Read by 1/8", read_confirmations=[{"user_name": "Karthik Raja", "confirmed_at": "2026-12-03"}]),
            SopItem(title="File a grant tranche", department="Grants", department_steps="Grants · 8 steps", content_markdown="1. Attach CA-signed UC and SoE.\n2. Confirm Knowledge Partner bank KYC.\n3. Record India Post Speed Post tracking ID.", read_stats="Read by 1/3", read_confirmations=[{"user_name": "Meena Krishnan", "confirmed_at": "2026-12-04"}]),
            AdrRecord(code="ADR-007", title="Modular monolith vs microservices", status="Accepted", date_label="Nov 12", author="Karthik R", context_md="Small engineering team running 10 integrated modules.", decision_md="Adopt FastAPI Modular Monolith with 10 isolated PostgreSQL schemas.", consequences_md="Single deployment unit with clear vertical schema boundaries."),
            AdrRecord(code="ADR-011", title="MobileFaceNet vs ArcFace", status="Accepted", date_label="Nov 30", author="Lakshmi N", context_md="Need <120ms face match latency on edge RTX GPU node.", decision_md="Use InsightFace ArcFace embeddings with Wi-Fi BSSID check.", consequences_md="Higher accuracy under office lighting conditions."),
            AdrRecord(code="ADR-013", title="Redis for async workers", status="Proposed", date_label="Dec 04", author="Divya S", context_md="PDF rendering and statutory sweeps block HTTP worker threads.", decision_md="Use Redis 7 broker + Celery Beat workers.", consequences_md="Decoupled scheduled jobs and WebSocket notifications."),
            MeetingMinuteAction(meeting_title="Sprint review · Dec 05", attendees="Vikram, Karthik R, Divya S", agenda_notes="Reviewed VisionGate v2.5 webhooks & CRM renewals.", owner_name="Divya S", action_text="Fix webhook retry (→ NOS-142)", done=True),
            MeetingMinuteAction(meeting_title="Sprint review · Dec 05", attendees="Meena K, Vikram Nair", agenda_notes="Kongu AMC pricing & staging UAT feedback.", owner_name="Meena Krishnan", action_text="Draft Kongu AMC quote (→ CRM)", done=False),
            MeetingMinuteAction(meeting_title="Sprint review · Dec 05", attendees="Karthik R, Aarav S", agenda_notes="Bi-weekly intern evaluation rubric calibration.", owner_name="Karthik Raja", action_text="Intern review rubric update (→ Internships)", done=False),
            BrandAsset(asset_name="PeopleSync Logo Mark", category="Logo", format_label="SVG", description="Primary vector monogram + wordmark", hex_or_meta="#3F3BD6 · Vector", download_content='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 40"><rect width="40" height="40" rx="10" fill="#3F3BD6"/><text x="13" y="27" fill="#fff" font-size="22" font-family="sans-serif" font-weight="bold">P</text><text x="50" y="26" fill="#17181C" font-size="16" font-family="sans-serif" font-weight="bold">PeopleSync</text></svg>', mime_type="image/svg+xml", file_size_label="2 KB"),
            BrandAsset(asset_name="UI Design Tokens", category="Color Palette", format_label="JSON", description="Light/Dark CSS token export", hex_or_meta="#3F3BD6 / #17B6A0", download_content='{"brand":{"accent":"#3F3BD6","teal":"#17B6A0","ink":"#17181C","paper":"#F6F5F1","amber":"#E2A43B"}}', mime_type="application/json", file_size_label="1 KB"),
            BrandAsset(asset_name="Official Letterhead Spec", category="Template", format_label="TXT", description="CIN/GSTIN corporate header template", hex_or_meta="A4 · Print Ready", download_content="Nuvam Infotech Private Limited | PeopleSync\nCoimbatore, Tamil Nadu\nCIN: U72900TZ2024PTC041200 | GSTIN: 33AAFCN9912K1Z5\n", mime_type="text/plain", file_size_label="1 KB"),
            BrandAsset(asset_name="Email Signature Kit", category="Template", format_label="HTML", description="Standardized team HTML signature", hex_or_meta="600px · Responsive", download_content='<div style="font-family:sans-serif"><b>Team Member</b><br/>PeopleSync · Nuvam Infotech</div>', mime_type="text/html", file_size_label="1 KB"),
        ]
    )

    if founder_user:
        db.add(
            AuditLog(
                actor_id=founder_user.id,
                actor_name=founder_user.full_name,
                ip_address="103.21.x.x",
                module="Finance",
                action="Seed ledger",
                entity_type="System",
                entity_id="INIT-2026",
                new_values={"status": "initialized"},
            )
        )
    db.add(
        BackupSnapshot(
            engine="postgresql",
            artifact_path="vault/backups/peoplesync-baseline.sql.enc",
            size_bytes=482304,
            sha256_checksum="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            restore_verified=True,
            tables_verified=42,
            rpo_target="< 24h",
            status="Verified",
            triggered_by="Scheduled 02:00 IST",
        )
    )

    await db.commit()
