"""Idempotent database seeder for all 10 PeopleSync modules and 8 RBAC roles."""

from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import DEFAULT_RBAC_MATRIX, MODULE_NAMES
from app.core.security import hash_password, verify_password
from app.domains.compliance.models import (
    ComplianceObligation,
    Grant,
    GrantTranche,
    KnowledgePartner,
    LegalDocument,
)
from app.domains.crm.models import Contract, CrmAccount, Deal, InteractionLog, Quotation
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
    AttendanceLog,
    EmployeeProfile,
    LeaveRequest,
    OKR,
    PolicyAcknowledgment,
)
from app.domains.iam_audit.models import (
    AuditLog,
    AutomationRule,
    NotificationItem,
    Role,
    RolePermission,
    User,
    WebhookDelivery,
)
from app.domains.infra.models import (
    CloudResource,
    DomainSslLicense,
    HardwareAsset,
    Incident,
    SecretMetadata,
    ServerGpuNode,
)
from app.domains.internships.models import (
    Applicant,
    Certificate,
    Cohort,
    Intern,
    InternStandup,
    MentorReview,
)
from app.domains.kb.models import AdrRecord, MeetingMinuteAction, SopItem, WikiPage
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
        db.add(Role(name=role_name, display_name=display))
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
    db.add_all(
        [
            Cohort(code="W25", name="Winter W25 (ends Jan 10)", progress_pct=88, status="Active"),
            Cohort(code="S26", name="Summer S26", progress_pct=100, status="Done"),
            Cohort(code="W26", name="Winter W26", progress_pct=12, status="Active"),
            Applicant(full_name="Sanjay Kumar", college_track="CIT · Flutter", stage="Applied"),
            Applicant(full_name="Harini S", college_track="PSG Tech · AI/CV", stage="Applied"),
            Applicant(full_name="Priya D", college_track="KCT · Full-Stack", stage="Screened"),
            Applicant(full_name="Irfan M", college_track="Amrita · Cloud", stage="Tech Task"),
            Applicant(full_name="Aarav Menon", college_track="CBE Tech · Full-Stack", stage="Interview"),
            Applicant(full_name="Lakshmi V", college_track="NIT Trichy · AI/CV", stage="Offered", badge="Offered"),
            Applicant(full_name="Vikram S", college_track="SRM · Flutter", stage="Joined", badge="Joined"),
            Intern(full_name="Aarav Menon", track="Full-Stack", mentor_name="Karthik R", duration_label="3 mo", monthly_stipend=Decimal("8000.00"), status="Active"),
            Intern(full_name="Harini S", track="AI/CV", mentor_name="Lakshmi N", duration_label="6 mo", monthly_stipend=Decimal("10000.00"), status="Active"),
            Intern(full_name="Vikram S", track="Flutter", mentor_name="Arjun P", duration_label="3 mo", monthly_stipend=Decimal("0.00"), status="Active"),
            InternStandup(intern_name="Aarav Menon", summary="Done: sync API · Tomorrow: tests · Blockers: none"),
            InternStandup(intern_name="Harini S", summary="Done: model eval · Blockers: GPU queue"),
            MentorReview(intern_name="Aarav Menon", code_quality=4, punctuality=5, problem_solving=4, ownership=3, ppo_score_pct=82, eligibility="Eligible"),
            MentorReview(intern_name="Harini S", code_quality=4, punctuality=4, problem_solving=4, ownership=4, ppo_score_pct=74, eligibility="Review"),
            Certificate(cert_verification_code="NV-CRT-2026-0098", intern_name="Aarav Menon", track="Full-Stack", cert_type="Completion", status="Queued"),
            Certificate(cert_verification_code="NV-CRT-2026-0091", intern_name="Meera K", track="AI/CV", cert_type="LoR", status="Issued"),
            Certificate(cert_verification_code="NV-CRT-2026-0088", intern_name="Rohit P", track="Flutter", cert_type="Completion", status="Issued"),
        ]
    )

    # 5. HRMS
    db.add_all(
        [
            EmployeeProfile(full_name="Vikram Nair", title="Founder & Director", reports_to="Board"),
            EmployeeProfile(full_name="Karthik Raja", title="Tech Lead", reports_to="Founder"),
            EmployeeProfile(full_name="Meena Krishnan", title="BD Manager", reports_to="Founder"),
            EmployeeProfile(full_name="Divya S", title="Full-Stack Engineer", reports_to="Karthik Raja"),
            EmployeeProfile(full_name="Vignesh R", title="Flutter Engineer", reports_to="Karthik Raja"),
            EmployeeProfile(full_name="Lakshmi N", title="AI/CV Engineer", reports_to="Karthik Raja"),
            AttendanceLog(user_id="emp-divya", employee_name="Divya S", source="VISIONGATE", mode_detail="Office · face + geofence verified", checkin_time="09:02"),
            AttendanceLog(user_id="emp-vignesh", employee_name="Vignesh R", source="MOBILE_GEO", mode_detail="Remote · mobile geo", checkin_time="09:15"),
            AttendanceLog(user_id="emp-meena", employee_name="Meena K", source="MOBILE_GEO", mode_detail="Field · client site", checkin_time="09:40"),
            LeaveRequest(reference="LV-0412", employee_name="Vignesh R", leave_type="Casual", days=3, date_label="Dec 12–14", status="Pending"),
            OKR(objective="Ship VisionGate 2.5", progress_pct=58, status="Amber"),
            OKR(objective="Onboard 3 B2B clients", progress_pct=66, status="Green"),
            OKR(objective="Close grant tranche 2", progress_pct=60, status="Green"),
            PolicyAcknowledgment(policy_name="Code of Conduct", ack_pct=100, status="Signed"),
            PolicyAcknowledgment(policy_name="IP Assignment", ack_pct=94, status="Pending"),
            PolicyAcknowledgment(policy_name="POSH", ack_pct=89, status="Pending"),
            PolicyAcknowledgment(policy_name="InfoSec", ack_pct=83, status="Pending"),
        ]
    )

    # 6. CRM
    db.add_all(
        [
            CrmAccount(name="COXBIT Technologies", gstin="33AAFCC1234K1Z2", active_projects=2, total_billed="₹32.4L", open_tickets=1),
            CrmAccount(name="SIET Coimbatore", gstin="33AAATS5678M1Z9", active_projects=1, total_billed="₹11.0L", open_tickets=0),
            CrmAccount(name="Kongu Precision Pvt Ltd", gstin="33AABCK9012P1ZQ", active_projects=1, total_billed="₹9.6L", open_tickets=2),
            CrmAccount(name="Annapoorna Retail", gstin="33AAGFA3456R1Z7", active_projects=1, total_billed="₹5.9L", open_tickets=0),
            Deal(title="Chennai Smart Infra", account_name="Chennai Smart Infra", value_inr=Decimal("800000.00"), meta_label="₹8L · Apollo", stage="New Lead"),
            Deal(title="TextileCo Erode", account_name="TextileCo Erode", value_inr=Decimal("500000.00"), meta_label="₹5L · LinkedIn", stage="New Lead"),
            Deal(title="Kovai FinTech", account_name="Kovai FinTech", value_inr=Decimal("1200000.00"), meta_label="₹12L", stage="Contacted"),
            Deal(title="Kongu Precision AMC", account_name="Kongu Precision Pvt Ltd", value_inr=Decimal("600000.00"), meta_label="₹6L", stage="Discovery"),
            Deal(title="PSG Incubator LMS", account_name="PSG Incubator", value_inr=Decimal("1420000.00"), meta_label="₹14.2L", stage="Proposal Sent", badge="Sent"),
            Deal(title="Annapoorna Retail v2", account_name="Annapoorna Retail", value_inr=Decimal("900000.00"), meta_label="₹9L", stage="Negotiation", badge="Negotiation"),
            Deal(title="COXBIT Phase 3", account_name="COXBIT Technologies", value_inr=Decimal("1800000.00"), meta_label="₹18L", stage="Won", badge="Won"),
            Quotation(quote_code="Q-2026-031 v3", client_name="PSG Incubator", value_excl_gst=Decimal("1420000.00"), created_label="Dec 04", status="Review"),
            Quotation(quote_code="Q-2026-031 v2", client_name="PSG Incubator", value_excl_gst=Decimal("1600000.00"), created_label="Nov 28", status="Rejected"),
            Quotation(quote_code="Q-2026-029 v1", client_name="Annapoorna Retail", value_excl_gst=Decimal("900000.00"), created_label="Nov 19", status="Sent"),
            Contract(document_name="COXBIT MSA", counterparty="COXBIT", contract_type="MSA", expires_label="Mar 2028", status="Signed"),
            Contract(document_name="SIET MoA", counterparty="SIET", contract_type="MoA", expires_label="Jun 2027", status="Signed"),
            Contract(document_name="Kongu AMC", counterparty="Kongu Precision", contract_type="AMC", expires_label="Jan 04", status="Expiring"),
            Contract(document_name="PSG NDA", counterparty="PSG Incubator", contract_type="Mutual NDA", expires_label="—", status="Pending"),
            InteractionLog(actor_name="Meena K", account_name="Kongu Precision", summary="Discovery call: scope for QC mobile app", date_label="Dec 01"),
            InteractionLog(actor_name="Karthik R", account_name="Kongu Precision", summary="Demo feedback: add offline capture", date_label="Dec 03"),
            InteractionLog(actor_name="Meena K", account_name="Kongu Precision", summary="Negotiation on AMC pricing", date_label="Dec 05"),
        ]
    )

    # 7. Compliance & Grants
    db.add_all(
        [
            Grant(name="EDII-TN IVP", sanctioned_amount=Decimal("5000000.00"), received_amount=Decimal("3000000.00"), status_detail="Received ₹30.0L", status="Active"),
            Grant(name="StartupTN Seed", sanctioned_amount=Decimal("1000000.00"), received_amount=Decimal("0.00"), status_detail="Applied", status="Review"),
            Grant(name="MSME Champions", sanctioned_amount=Decimal("250000.00"), received_amount=Decimal("250000.00"), status_detail="Received 100%", status="Done"),
            GrantTranche(grant_name="EDII-TN IVP", tranche_label="Tranche 1 · advance", progress_pct=100, tracking_id="EE123450011IN", status="Done"),
            GrantTranche(grant_name="EDII-TN IVP", tranche_label="Tranche 2 · mid-term", progress_pct=60, tracking_id="EE123456789IN", status="In Progress"),
            GrantTranche(grant_name="EDII-TN IVP", tranche_label="Tranche 3 · final + UC", progress_pct=0, tracking_id="—", status="Upcoming"),
            KnowledgePartner(partner_name="SIET Coimbatore", partner_type="College", contact_person="Principal · Dr Ramesh", validity="Jun 2027", status="Active"),
            KnowledgePartner(partner_name="PSG Incubator", partner_type="Incubator", contact_person="Coordinator", validity="Mar 2027", status="Active"),
            KnowledgePartner(partner_name="Amrita Labs", partner_type="Research lab", contact_person="Dean R&D", validity="Draft MoU", status="Pending"),
            ComplianceObligation(form_name="GSTR-3B Nov", period="Nov 2026", owner="CA", due_label="Dec 20", window_label="14 days", status="Upcoming"),
            ComplianceObligation(form_name="TDS 24Q Q3", period="Q3 FY26", owner="Finance", due_label="Jan 31", window_label="56 days", status="Upcoming"),
            ComplianceObligation(form_name="AOC-4 FY26", period="FY 25-26", owner="CA", due_label="Oct 29", window_label="90 days", srn_arn="SRN F4…", status="Filed"),
            ComplianceObligation(form_name="GSTR-1", period="Nov 2026", owner="CA", due_label="Dec 11", window_label="Filed", srn_arn="ARN AA3312…", status="Filed"),
            LegalDocument(folder_name="Incorporation", description="COI · MOA / AOA", file_count=6),
            LegalDocument(folder_name="Tax", description="PAN · TAN · GST", file_count=5),
            LegalDocument(folder_name="IP & Trademarks", description="Filings", file_count=3),
            LegalDocument(folder_name="Developer Accounts", description="Apple · Google", file_count=4),
        ]
    )

    # 8. Infra & DevOps
    db.add_all(
        [
            HardwareAsset(asset_name="NVM-LT-014 MacBook Air", serial_number="C02XK1", holder_name="Rohit P", warranty_until="Jun 2027", status="Active"),
            HardwareAsset(asset_name="NVM-PH-003 Test phone", serial_number="R58M2", holder_name="Vignesh R", warranty_until="Mar 2027", status="Active"),
            HardwareAsset(asset_name="NVM-BIO-01 Biometric kit", serial_number="VG-0099", holder_name="Office", warranty_until="Dec 2028", status="Active"),
            ServerGpuNode(name="GPU Node 1", specs="RTX 4090 · 24GB VRAM", services="Ollama · InsightFace", gpu_pct=71, disk_pct=88, ram_pct=54, status="Healthy"),
            ServerGpuNode(name="Workstation WS-2", specs="64GB RAM", services="Docker · CI runner", gpu_pct=20, disk_pct=42, ram_pct=54, status="Healthy"),
            CloudResource(resource_name="oci-vm-prod-1", provider="OCI", project_tag="VisionGate", monthly_cost_inr=Decimal("14200.00")),
            CloudResource(resource_name="render-api", provider="Render", project_tag="COXBIT (billable)", monthly_cost_inr=Decimal("6800.00")),
            DomainSslLicense(item_name="peoplesync.in", vendor="GoDaddy", expires_label="31 days", auto_renew="Active"),
            DomainSslLicense(item_name="SSL · api.peoplesync.in", vendor="Cloudflare", expires_label="9 days", auto_renew="Active"),
            DomainSslLicense(item_name="Apple Developer", vendor="Apple", expires_label="Feb 2027", auto_renew="Pending"),
            SecretMetadata(key_name="DATABASE_URL", environment="prod", owner="Karthik R", last_rotated="38 days", status="Active"),
            SecretMetadata(key_name="RAZORPAY_KEY", environment="prod", owner="Finance", last_rotated="84 days", status="Expiring"),
            Incident(code="INC-019", service_name="COXBIT Portal", mttr_label="42 min", root_cause="DB pool exhaustion", status="Resolved"),
        ]
    )

    # 9. Knowledge Base
    db.add_all(
        [
            WikiPage(
                slug="coding-standards",
                section="Engineering",
                title="Coding standards",
                meta_label="v14 · edited by Karthik R · Version diff",
                body="All FastAPI routes use Pydantic v2 models and async SQLAlchemy sessions. Money is always numeric(14,2).",
                code_snippet='@router.post("/invoices")\nasync def create_invoice(body: InvoiceCreateIn): ...',
            ),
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
            SopItem(title="Generate a GST invoice", department_steps="Finance · 7 steps", read_stats="Read by 14/18"),
            SopItem(title="Deploy via Cloudflare Tunnel", department_steps="Delivery · 9 steps", read_stats="Read by 6/8"),
            SopItem(title="File a grant tranche", department_steps="Grants · 8 steps", read_stats="Read by 3/3"),
            AdrRecord(code="ADR-007", title="Modular monolith vs microservices", status="Accepted", date_label="Nov 12", author="Karthik R"),
            AdrRecord(code="ADR-011", title="MobileFaceNet vs ArcFace", status="Accepted", date_label="Nov 30", author="Lakshmi N"),
            AdrRecord(code="ADR-013", title="Redis for async workers", status="Proposed", date_label="Dec 04", author="Divya S"),
            MeetingMinuteAction(meeting_title="Sprint review · Dec 05", action_text="Fix webhook retry (→ NOS-142)", done=True),
            MeetingMinuteAction(meeting_title="Sprint review · Dec 05", action_text="Draft Kongu AMC quote (→ CRM)", done=False),
            MeetingMinuteAction(meeting_title="Sprint review · Dec 05", action_text="Intern review rubric update (→ Internships)", done=False),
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

    await db.commit()
