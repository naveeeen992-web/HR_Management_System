"""Idempotent rich test-data feeder populating all 55 tables across all 10 PostgreSQL schemas."""

import asyncio
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import SessionLocal, init_db
from app.core.seed import seed_database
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
    Expense,
    GrantLedger,
    Invoice,
    InvoiceItem,
    JournalEntry,
    JournalLine,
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
from app.domains.iam_audit.models import AutomationRule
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
from app.domains.kb.models import AdrRecord, MeetingMinuteAction, SopItem
from app.domains.projects.models import ChangeRequest, Milestone, Project, Release, Sprint, Task, TimeLog


async def _ensure_by_attr(db: AsyncSession, model, attr: str, value: object, factory):
    existing = await db.scalar(select(model).where(getattr(model, attr) == value))
    if existing is None:
        obj = factory()
        db.add(obj)
        return obj
    return existing


async def feed_test_data(db: AsyncSession) -> None:
    """Ensure rich testing rows exist in every schema without duplicating existing records."""
    await seed_database(db)

    # --- FINANCE: Invoice items, double-entry journals, expenses, grant ledgers, payroll ---
    ar_acct = await db.scalar(select(Account).where(Account.account_type == "AR"))
    rev_acct = await db.scalar(select(Account).where(Account.account_type == "REVENUE"))
    invoices = (await db.scalars(select(Invoice))).all()
    for inv in invoices:
        has_item = await db.scalar(select(InvoiceItem).where(InvoiceItem.invoice_id == inv.id))
        if has_item is None:
            db.add(
                InvoiceItem(
                    invoice_id=inv.id,
                    description=f"{inv.client_name} · Software & Engineering Services",
                    sac_code="998314",
                    qty=Decimal("1.00"),
                    rate=inv.subtotal,
                    line_total=inv.subtotal,
                )
            )
        has_je = await db.scalar(select(JournalEntry).where(JournalEntry.reference == inv.invoice_number))
        if has_je is None and ar_acct and rev_acct:
            je = JournalEntry(reference=inv.invoice_number, description=f"Invoice {inv.invoice_number} ({inv.client_name})")
            db.add(je)
            await db.flush()
            db.add(JournalLine(journal_entry_id=je.id, account_id=ar_acct.id, debit=inv.total_amount))
            db.add(JournalLine(journal_entry_id=je.id, account_id=rev_acct.id, credit=inv.total_amount))

    for ref, etype, cat, sub, cc, amt, tds, st in [
        ("EXP-2292", "CLAIM", "Client travel & fuel", "Meena Krishnan", "CRM & BD", Decimal("6400.00"), Decimal("0.00"), "Pending"),
        ("EXP-2293", "CLAIM", "Test device accessories", "Vignesh R", "PeopleSync Attend", Decimal("4250.00"), Decimal("0.00"), "Approved"),
        ("VB-078", "VENDOR_BILL", "UI/UX design retainer", "Freelance designer", "COXBIT Portal", Decimal("45000.00"), Decimal("4500.00"), "Approved"),
        ("VB-079", "VENDOR_BILL", "Cloudflare & DNS Pro", "Cloudflare", "Infrastructure", Decimal("9800.00"), Decimal("0.00"), "Paid"),
    ]:
        await _ensure_by_attr(
            db,
            Expense,
            "reference",
            ref,
            lambda r=ref, et=etype, c=cat, s=sub, cc_=cc, a=amt, t=tds, st_=st: Expense(
                reference=r, expense_type=et, category=c, submitted_by=s, cost_center=cc_, amount=a, tds_deducted=t, status=st_
            ),
        )

    for head, alloc, util, health in [
        ("Cloud", Decimal("700000.00"), Decimal("336000.00"), "Green"),
        ("Consumables", Decimal("500000.00"), Decimal("100000.00"), "Green"),
    ]:
        await _ensure_by_attr(
            db,
            GrantLedger,
            "budget_head",
            head,
            lambda h=head, a=alloc, u=util, hl=health: GrantLedger(
                grant_name="EDII-TN IVP", budget_head=h, allocated_amount=a, utilized_amount=u, health=hl
            ),
        )

    pr = await db.scalar(select(PayrollRun))
    if pr is None:
        pr = PayrollRun(period_label="Dec 2026", total_payout=Decimal("324400.00"), status="Draft")
        db.add(pr)
        await db.flush()
    existing_ps = (await db.scalars(select(Payslip))).all()
    if len(existing_ps) < 4:
        for name, rtype, days, pay, st in [
            ("Karthik Raja", "Staff", 30, Decimal("88000.00"), "Draft"),
            ("Divya S", "Staff", 30, Decimal("62400.00"), "Draft"),
            ("Vignesh R", "Staff", 29, Decimal("54000.00"), "Draft"),
            ("Lakshmi N", "Staff", 30, Decimal("68000.00"), "Draft"),
            ("Aarav Menon", "Intern", 26, Decimal("8000.00"), "Draft"),
            ("Harini S", "Intern", 26, Decimal("10000.00"), "Draft"),
        ]:
            await _ensure_by_attr(
                db,
                Payslip,
                "recipient_name",
                name,
                lambda n=name, rt=rtype, d=days, p=pay, s=st, rid=pr.id: Payslip(
                    payroll_run_id=rid, recipient_name=n, recipient_type=rt, payable_days=d, net_pay=p, status=s
                ),
            )

    # --- PROJECTS: Sprints, Tasks, Milestones, CRs, TimeLogs, Releases ---
    await _ensure_by_attr(db, Sprint, "name", "Sprint 25", lambda: Sprint(name="Sprint 25", date_range="Dec 15–28", status="Planned"))
    for code, title, stg, pts, prio, assg in [
        ("NOS-137", "Leave overlap warn", "QA", 3, None, "Divya S"),
        ("NOS-133", "Audit diff viewer", "Done", 5, None, "Karthik Raja"),
        ("NOS-155", "Cert QR styling", "Ready", 2, None, "Aarav Menon"),
        ("NOS-158", "GSTR-2B reconciliation", "Backlog", 5, "High", "Priya Finance"),
    ]:
        await _ensure_by_attr(
            db,
            Task,
            "code",
            code,
            lambda c=code, t=title, s=stg, p=pts, pr_=prio, a=assg: Task(
                code=c, title=t, stage=s, story_points=p, priority=pr_, assignee_name=a
            ),
        )

    cox = await db.scalar(select(Project).where(Project.name == "COXBIT Portal"))
    siet = await db.scalar(select(Project).where(Project.name == "SIET LMS"))
    if cox:
        await _ensure_by_attr(db, Milestone, "title", "M1 Discovery & design", lambda: Milestone(project_id=cox.id, title="M1 Discovery & design", amount=Decimal("320000.00"), due_date="Nov 15", status="Done"))
        await _ensure_by_attr(db, Milestone, "title", "M3 Admin web & UAT", lambda: Milestone(project_id=cox.id, title="M3 Admin web & UAT", amount=Decimal("485000.00"), due_date="Jan 05", status="Upcoming"))
        await _ensure_by_attr(db, ChangeRequest, "code", "CR-05", lambda: ChangeRequest(code="CR-05", project_id=cox.id, description="Bulk CSV/Excel export", extra_cost=Decimal("35000.00"), status="Pending"))
    if siet:
        await _ensure_by_attr(db, Milestone, "title", "LMS Exam Module", lambda: Milestone(project_id=siet.id, title="LMS Exam Module", amount=Decimal("180000.00"), due_date="Dec 02", status="In Progress"))

    if len((await db.scalars(select(TimeLog))).all()) == 0:
        db.add_all(
            [
                TimeLog(task_code="NOS-142", user_name="Divya S", hours=Decimal("7.00"), billable=True, notes="Webhook retry backoff"),
                TimeLog(task_code="COXBIT API review", user_name="Karthik Raja", hours=Decimal("9.50"), billable=True, notes="SOW milestone review"),
                TimeLog(task_code="NOS-146", user_name="Aarav Menon", hours=Decimal("6.00"), billable=False, notes="Intern task sync API"),
                TimeLog(task_code="Stand-ups & ceremonies", user_name="Meena Krishnan", hours=Decimal("2.50"), billable=False, notes="Weekly sprint sync"),
            ]
        )

    await _ensure_by_attr(db, Release, "version", "v2.5.0-rc", lambda: Release(version="v2.5.0-rc", environment="Staging", release_date="Dec 05", uat_status="Pending", status="In Progress"))
    await _ensure_by_attr(db, Release, "version", "v2.4.0", lambda: Release(version="v2.4.0", environment="Production", release_date="Nov 18", uat_status="Signed", status="Live"))

    # --- INTERNSHIPS ---
    await _ensure_by_attr(db, Cohort, "code", "S26", lambda: Cohort(code="S26", name="Summer S26", progress_pct=100, status="Done"))
    for name, track, stg, badge in [
        ("Harini S", "PSG Tech · AI/CV", "Applied", None),
        ("Irfan M", "Amrita · Cloud", "Tech Task", None),
        ("Aarav Menon", "CBE Tech · Full-Stack", "Interview", None),
        ("Lakshmi V", "NIT Trichy · AI/CV", "Offered", "Offered"),
        ("Vikram S", "SRM · Flutter", "Joined", "Joined"),
    ]:
        await _ensure_by_attr(
            db,
            Applicant,
            "full_name",
            name,
            lambda n=name, tr=track, s=stg, b=badge: Applicant(full_name=n, college_track=tr, stage=s, badge=b),
        )
    await _ensure_by_attr(db, Intern, "full_name", "Vikram S", lambda: Intern(full_name="Vikram S", track="Flutter", mentor_name="Arjun P", duration_label="3 mo", monthly_stipend=Decimal("0.00"), status="Active"))
    await _ensure_by_attr(db, InternStandup, "intern_name", "Harini S", lambda: InternStandup(intern_name="Harini S", summary="Done: model eval · Tomorrow: ONNX export · Blockers: GPU queue"))
    await _ensure_by_attr(db, MentorReview, "intern_name", "Harini S", lambda: MentorReview(intern_name="Harini S", code_quality=4, punctuality=4, problem_solving=4, ownership=4, ppo_score_pct=74, eligibility="Review"))
    await _ensure_by_attr(db, Certificate, "cert_verification_code", "NV-CRT-2026-0088", lambda: Certificate(cert_verification_code="NV-CRT-2026-0088", intern_name="Rohit P", track="Flutter", cert_type="Completion", status="Issued"))

    # --- HRMS ---
    for name, title, mgr in [
        ("Vignesh R", "Flutter Engineer", "Karthik Raja"),
        ("Lakshmi N", "AI/CV Engineer", "Karthik Raja"),
    ]:
        await _ensure_by_attr(db, EmployeeProfile, "full_name", name, lambda n=name, t=title, m=mgr: EmployeeProfile(full_name=n, title=t, reports_to=m))

    for uid, name, src, detail, tm in [
        ("emp-vignesh", "Vignesh R", "MOBILE_GEO", "Remote · mobile geo", "09:15"),
        ("emp-meena", "Meena Krishnan", "MOBILE_GEO", "Field · client site", "09:40"),
        ("emp-karthik", "Karthik Raja", "VISIONGATE", "Office · face + geofence verified", "08:55"),
    ]:
        await _ensure_by_attr(
            db,
            AttendanceLog,
            "user_id",
            uid,
            lambda u=uid, n=name, s=src, d=detail, t=tm: AttendanceLog(
                user_id=u, employee_name=n, source=s, mode_detail=d, checkin_time=t
            ),
        )

    for ref, emp, ltype, days, dt, st in [
        ("LV-0415", "Divya S", "Casual", 2, "Dec 12–13", "Pending"),
        ("LV-0416", "Arjun P", "Earned", 1, "Dec 26", "Approved"),
    ]:
        await _ensure_by_attr(
            db,
            LeaveRequest,
            "reference",
            ref,
            lambda r=ref, e=emp, lt=ltype, d=days, dt_=dt, st_=st: LeaveRequest(
                reference=r, employee_name=e, leave_type=lt, days=d, date_label=dt_, status=st_
            ),
        )

    await _ensure_by_attr(db, OKR, "objective", "Close grant tranche 2", lambda: OKR(objective="Close grant tranche 2", progress_pct=60, status="Green"))
    await _ensure_by_attr(db, PolicyAcknowledgment, "policy_name", "POSH", lambda: PolicyAcknowledgment(policy_name="POSH", ack_pct=89, status="Pending"))
    await _ensure_by_attr(db, PolicyAcknowledgment, "policy_name", "InfoSec", lambda: PolicyAcknowledgment(policy_name="InfoSec", ack_pct=83, status="Pending"))

    # --- CRM ---
    for name, gstin, ap, tb, ot in [
        ("Kongu Precision Pvt Ltd", "33AABCK9012P1ZQ", 1, "₹9.6L", 2),
        ("Annapoorna Retail", "33AAGFA3456R1Z7", 1, "₹5.9L", 0),
    ]:
        await _ensure_by_attr(db, CrmAccount, "name", name, lambda n=name, g=gstin, a=ap, t=tb, o=ot: CrmAccount(name=n, gstin=g, active_projects=a, total_billed=t, open_tickets=o))

    for title, acct, val, meta, stg, badge in [
        ("TextileCo Erode", "TextileCo Erode", Decimal("500000.00"), "₹5L · LinkedIn", "New Lead", None),
        ("Kovai FinTech", "Kovai FinTech", Decimal("1200000.00"), "₹12L", "Contacted", None),
        ("Kongu Precision AMC", "Kongu Precision Pvt Ltd", Decimal("600000.00"), "₹6L", "Discovery", None),
        ("COXBIT Phase 3", "COXBIT Technologies", Decimal("1800000.00"), "₹18L", "Won", "Won"),
    ]:
        await _ensure_by_attr(db, Deal, "title", title, lambda t=title, a=acct, v=val, m=meta, s=stg, b=badge: Deal(title=t, account_name=a, value_inr=v, meta_label=m, stage=s, badge=b))

    for qc, cn, val, cl, st in [
        ("Q-2026-031 v2", "PSG Incubator", Decimal("1600000.00"), "Nov 28", "Rejected"),
        ("Q-2026-029 v1", "Annapoorna Retail", Decimal("900000.00"), "Nov 19", "Sent"),
    ]:
        await _ensure_by_attr(db, Quotation, "quote_code", qc, lambda q=qc, c=cn, v=val, l=cl, s=st: Quotation(quote_code=q, client_name=c, value_excl_gst=v, created_label=l, status=s))

    for doc, cp, ct, exp, st in [
        ("SIET MoA", "SIET", "MoA", "Jun 2027", "Signed"),
        ("Kongu AMC", "Kongu Precision", "AMC", "Jan 04", "Expiring"),
        ("PSG NDA", "PSG Incubator", "Mutual NDA", "—", "Pending"),
    ]:
        await _ensure_by_attr(db, Contract, "document_name", doc, lambda d=doc, c=cp, t=ct, e=exp, s=st: Contract(document_name=d, counterparty=c, contract_type=t, expires_label=e, status=s))

    if len((await db.scalars(select(InteractionLog))).all()) < 3:
        db.add_all(
            [
                InteractionLog(actor_name="Meena K", account_name="Kongu Precision", summary="Discovery call: scope for QC mobile app", date_label="Dec 01"),
                InteractionLog(actor_name="Karthik R", account_name="Kongu Precision", summary="Demo feedback: add offline capture", date_label="Dec 03"),
            ]
        )

    # --- COMPLIANCE ---
    await _ensure_by_attr(db, Grant, "name", "MSME Champions", lambda: Grant(name="MSME Champions", sanctioned_amount=Decimal("250000.00"), received_amount=Decimal("250000.00"), status_detail="Received 100%", status="Done"))
    await _ensure_by_attr(db, GrantTranche, "tranche_label", "Tranche 1 · advance", lambda: GrantTranche(grant_name="EDII-TN IVP", tranche_label="Tranche 1 · advance", progress_pct=100, tracking_id="EE123450011IN", status="Done"))
    await _ensure_by_attr(db, GrantTranche, "tranche_label", "Tranche 3 · final + UC", lambda: GrantTranche(grant_name="EDII-TN IVP", tranche_label="Tranche 3 · final + UC", progress_pct=0, tracking_id="—", status="Upcoming"))
    await _ensure_by_attr(db, KnowledgePartner, "partner_name", "PSG Incubator", lambda: KnowledgePartner(partner_name="PSG Incubator", partner_type="Incubator", contact_person="Coordinator", validity="Mar 2027", status="Active"))
    await _ensure_by_attr(db, KnowledgePartner, "partner_name", "Amrita Labs", lambda: KnowledgePartner(partner_name="Amrita Labs", partner_type="Research lab", contact_person="Dean R&D", validity="Draft MoU", status="Pending"))
    await _ensure_by_attr(db, ComplianceObligation, "form_name", "TDS 24Q Q3", lambda: ComplianceObligation(form_name="TDS 24Q Q3", period="Q3 FY26", owner="Finance", due_label="Jan 31", window_label="56 days", status="Upcoming"))
    await _ensure_by_attr(db, ComplianceObligation, "form_name", "AOC-4 FY26", lambda: ComplianceObligation(form_name="AOC-4 FY26", period="FY 25-26", owner="CA", due_label="Oct 29", window_label="90 days", srn_arn="SRN F4…", status="Filed"))
    await _ensure_by_attr(db, LegalDocument, "folder_name", "IP & Trademarks", lambda: LegalDocument(folder_name="IP & Trademarks", description="Filings", file_count=3))
    await _ensure_by_attr(db, LegalDocument, "folder_name", "Developer Accounts", lambda: LegalDocument(folder_name="Developer Accounts", description="Apple · Google", file_count=4))

    # --- INFRA & DEVOPS ---
    await _ensure_by_attr(db, HardwareAsset, "serial_number", "R58M2", lambda: HardwareAsset(asset_name="NVM-PH-003 Test phone", serial_number="R58M2", holder_name="Vignesh R", warranty_until="Mar 2027", status="Active"))
    await _ensure_by_attr(db, HardwareAsset, "serial_number", "VG-0099", lambda: HardwareAsset(asset_name="NVM-BIO-01 Biometric kit", serial_number="VG-0099", holder_name="Office", warranty_until="Dec 2028", status="Active"))
    await _ensure_by_attr(db, ServerGpuNode, "name", "Workstation WS-2", lambda: ServerGpuNode(name="Workstation WS-2", specs="64GB RAM", services="Docker · CI runner", gpu_pct=20, disk_pct=42, ram_pct=54, status="Healthy"))
    await _ensure_by_attr(db, CloudResource, "resource_name", "render-api", lambda: CloudResource(resource_name="render-api", provider="Render", project_tag="COXBIT (billable)", monthly_cost_inr=Decimal("6800.00")))
    await _ensure_by_attr(db, CloudResource, "resource_name", "aws-s3-backups", lambda: CloudResource(resource_name="aws-s3-backups", provider="AWS", project_tag="Backups", monthly_cost_inr=Decimal("4200.00")))
    await _ensure_by_attr(db, DomainSslLicense, "item_name", "peoplesync.in", lambda: DomainSslLicense(item_name="peoplesync.in", vendor="GoDaddy", expires_label="31 days", auto_renew="Active"))
    await _ensure_by_attr(db, DomainSslLicense, "item_name", "Apple Developer", lambda: DomainSslLicense(item_name="Apple Developer", vendor="Apple", expires_label="Feb 2027", auto_renew="Pending"))
    await _ensure_by_attr(db, SecretMetadata, "key_name", "RAZORPAY_KEY", lambda: SecretMetadata(key_name="RAZORPAY_KEY", environment="prod", owner="Finance", last_rotated="84 days", status="Expiring"))
    await _ensure_by_attr(db, Incident, "code", "INC-020", lambda: Incident(code="INC-020", service_name="VisionGate Webhook", mttr_label="18 min", root_cause="TLS cert rotation", status="Resolved"))

    # --- KNOWLEDGE BASE ---
    await _ensure_by_attr(db, SopItem, "title", "Deploy via Cloudflare Tunnel", lambda: SopItem(title="Deploy via Cloudflare Tunnel", department_steps="Delivery · 9 steps", read_stats="Read by 6/8"))
    await _ensure_by_attr(db, SopItem, "title", "File a grant tranche", lambda: SopItem(title="File a grant tranche", department_steps="Grants · 8 steps", read_stats="Read by 3/3"))
    await _ensure_by_attr(db, AdrRecord, "code", "ADR-011", lambda: AdrRecord(code="ADR-011", title="MobileFaceNet vs ArcFace", status="Accepted", date_label="Nov 30", author="Lakshmi N"))
    await _ensure_by_attr(db, AdrRecord, "code", "ADR-013", lambda: AdrRecord(code="ADR-013", title="Redis for async workers", status="Proposed", date_label="Dec 04", author="Divya S"))
    await _ensure_by_attr(db, MeetingMinuteAction, "action_text", "Fix webhook retry (→ NOS-142)", lambda: MeetingMinuteAction(meeting_title="Sprint review · Dec 05", action_text="Fix webhook retry (→ NOS-142)", done=True))
    await _ensure_by_attr(db, MeetingMinuteAction, "action_text", "Intern review rubric update (→ Internships)", lambda: MeetingMinuteAction(meeting_title="Sprint review · Dec 05", action_text="Intern review rubric update (→ Internships)", done=False))

    # --- AUTOMATION RULES ---
    await _ensure_by_attr(db, AutomationRule, "name", "Deal Won → Provision Project", lambda: AutomationRule(name="Deal Won → Provision Project", trigger_event="CRM deal moves to Won", condition_expr="Value > ₹1L", action_expr="Create Project + Kickoff Invoice"))

    await db.commit()


async def _main() -> None:
    await init_db()
    async with SessionLocal() as db:
        await feed_test_data(db)


if __name__ == "__main__":
    asyncio.run(_main())
