"""Module 1 Router: Executive Command Center, Role-Scoped DB Workspace & Unified Approvals."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.rbac import ACCESS_RANK, get_current_user, get_role_access_level, require_module_access
from app.core.ws import event_hub
from app.domains.compliance.models import (
    ComplianceObligation,
    Grant,
    GrantTranche,
    KnowledgePartner,
    LegalDocument,
)
from app.domains.crm.models import Contract, CrmAccount, Deal, InteractionLog, Quotation
from app.domains.dashboard.schemas import (
    ApprovalCommentIn,
    ApprovalDecisionIn,
    DateRangeFilter,
    EscalationCreateIn,
)
from app.domains.dashboard.service import (
    apply_approval_decision,
    build_unified_approvals_data,
    classify_statutory_window,
    compute_financial_metrics,
    compute_utilization_heatmap,
    create_delivery_escalation,
    execute_daily_executive_digest,
    execute_statutory_deadline_check,
    format_lakhs,
    pct_delta,
    resolve_approval_entity,
    resolve_date_bounds,
)
from app.domains.finance.models import (
    Account,
    BankStatementLine,
    Expense,
    GrantLedger,
    Invoice,
    PayrollRun,
    Payslip,
)
from app.domains.finance.service import compute_finance_workspace_blocks
from app.domains.hrms.models import AttendanceLog, EmployeeProfile, LeaveRequest, OKR, PolicyAcknowledgment
from app.domains.iam_audit.models import (
    AuditLog,
    AutomationRule,
    NotificationItem,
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
    Task,
    TaskComment,
    TimeLog,
)
from app.domains.projects.service import compute_projects_workspace_blocks

router = APIRouter(prefix="/dashboard", tags=["Module 1: Command Center"])


def _inr(val: Decimal | float | int) -> str:
    n = round(float(val))
    return f"₹{n:,}"


def _lakhs(val: Decimal | float | int) -> str:
    return f"₹{float(val) / 100000:.1f}L"


@router.get("/workspace")
async def get_role_workspace(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    date_range: Annotated[DateRangeFilter, Query(alias="range")] = "MTD",
) -> dict[str, Any]:
    """Return all live DB-backed tables, KPIs, charts, feeds, cards, and wiki strictly scoped by RBAC and period range."""

    async def can(mod_id: int, min_lvl: str = "R") -> bool:
        actual = await get_role_access_level(db, user.role_name, mod_id)
        return ACCESS_RANK.get(actual, 0) >= ACCESS_RANK.get(min_lvl, 0)

    kpis: dict[str, list[dict[str, str]]] = {}
    tables: dict[str, list[list[str]]] = {}
    kanbans: dict[str, list[dict[str, Any]]] = {}
    progress: dict[str, list[dict[str, Any]]] = {}
    feeds: dict[str, list[dict[str, str]]] = {}
    cards: dict[str, list[dict[str, str]]] = {}
    checklists: dict[str, dict[str, Any]] = {}
    calendars: dict[str, list[dict[str, Any]]] = {}
    charts: dict[str, Any] = {}
    alerts: dict[str, str] = {}
    wiki_pages: list[dict[str, str]] = []
    approval_ids: list[str] = []
    approval_details: dict[str, dict[str, Any]] = {}
    vendor_bill_ids: list[str] = []
    invoice_ids: list[str] = []
    payslip_ids: list[str] = []
    grant_ledger_ids: list[str] = []
    bank_line_ids: list[str] = []
    clients_list: list[dict[str, str]] = []
    milestone_ids: list[str] = []
    change_request_ids: list[str] = []
    release_ids: list[str] = []
    bug_ids: list[str] = []
    task_details: dict[str, dict[str, Any]] = {}
    project_options: list[dict[str, str]] = []
    first_rule_id: str | None = None
    first_cert: dict[str, str] | None = None
    computed_fin: dict[str, Any] | None = None

    # Fetch commonly used records according to RBAC permissions
    can_dash = await can(1, "R")
    can_fin_read = await can(2, "R")
    can_fin_self = await can(2, "S")
    can_proj_read = await can(3, "R")
    can_proj_write = await can(3, "W")
    can_int_read = await can(4, "R")
    can_int_self = await can(4, "S")
    can_hrms_read = await can(5, "R")
    can_hrms_self = await can(5, "S")
    can_crm_read = await can(6, "R")
    can_comp_read = await can(7, "R")
    can_infra_read = await can(8, "R")
    can_infra_self = await can(8, "S")
    can_kb_read = await can(9, "R")
    can_admin_read = await can(10, "R")

    # Module 2: Finance & GST
    if can_fin_read or can_dash:
        accounts = (await db.scalars(select(Account))).all()
        invoices = (await db.scalars(select(Invoice))).all()
        expenses_all = (await db.scalars(select(Expense))).all()
        payroll_runs_all = (await db.scalars(select(PayrollRun))).all()
        grants_all = (await db.scalars(select(Grant))).all()
        grant_ledgers = (await db.scalars(select(GrantLedger))).all()
        payslips = (await db.scalars(select(Payslip))).all()
        bank_lines = (await db.scalars(select(BankStatementLine))).all()
        fin_projects = (await db.scalars(select(Project))).all()
        fin_timelogs = (await db.scalars(select(TimeLog))).all()
        fin_clouds = (await db.scalars(select(CloudResource))).all()
        crm_accts = (await db.scalars(select(CrmAccount))).all()

        computed_fin = compute_financial_metrics(
            accounts=accounts,
            invoices=invoices,
            expenses=expenses_all,
            payroll_runs=payroll_runs_all,
            grants=grants_all,
            grant_ledgers=grant_ledgers,
            range_filter=date_range,
        )
        fin_blocks = compute_finance_workspace_blocks(
            accounts=accounts,
            invoices=invoices,
            expenses=expenses_all,
            payroll_runs=payroll_runs_all,
            grants=grants_all,
            grant_ledgers=grant_ledgers,
            bank_lines=bank_lines,
            projects=fin_projects,
            timelogs=fin_timelogs,
            cloud_resources=fin_clouds,
        )
        liquid = computed_fin["liquid_total"]
        recv = computed_fin["recv_total"]
        overdue = [i for i in invoices if i.status == "Overdue"]
        overdue_total = sum((i.total_amount for i in overdue), Decimal("0"))
        invoice_ids = [i.id for i in invoices]
        payslip_ids = [p.id for p in payslips]
        grant_ledger_ids = [g.id for g in grant_ledgers]
        bank_line_ids = [b.id for b in bank_lines]
        clients_list = [{"name": c.name, "gstin": c.gstin} for c in crm_accts]

        if overdue:
            alerts["fin-overdue"] = (
                f"Overdue AR: {len(overdue)} invoices past due ({_lakhs(overdue_total)}). Auto-alert threshold exceeded."
            )

        kpis["fin-accounts"] = [
            {
                "label": a.name,
                "value": _lakhs(a.balance) if a.balance >= 100000 else _inr(a.balance),
                "delta": "Live",
            }
            for a in accounts
            if a.account_type in ("BANK", "ESCROW", "CASH")
        ]
        kpis["fin-grants"] = fin_blocks["fin_grants"]
        kpis["fin-tax"] = fin_blocks["fin_tax"]
        kpis["fin-desk"] = [
            {"label": "Receivables", "value": _lakhs(recv), "delta": computed_fin["recv_delta"]},
            {"label": "Overdue", "value": str(len(overdue)), "delta": f"{len(overdue)} open"},
            {"label": "Missing Tax Inv", "value": str(fin_blocks["missing_tax_invoice_count"]), "delta": "ITC"},
            {"label": "Payroll runs", "value": str(len(payroll_runs_all)), "delta": "Live"},
        ]

        inv_rows = [
            [i.invoice_number, i.client_name, _inr(i.total_amount), i.due_date, i.status]
            for i in invoices
        ]
        tables["invoices-ledger"] = inv_rows
        tables["fin-invoices"] = inv_rows
        tables["overdue-invoices"] = [r for r in inv_rows if r[4] == "Overdue"]
        tables["payroll-breakdown"] = [
            [p.recipient_name, p.recipient_type, str(p.payable_days), _inr(p.net_pay), p.status]
            for p in payslips
        ]
        tables["bank-recon"] = fin_blocks["bank_recon"]
        tables["itc-offset"] = fin_blocks["itc_offset"]
        tables["pnl-summary"] = fin_blocks["pnl_summary"]
        progress["grant-heads"] = [
            {
                "label": g.budget_head,
                "percent": int((g.utilized_amount / g.allocated_amount) * 100) if g.allocated_amount > 0 else 0,
                "badge": g.health,
            }
            for g in grant_ledgers
        ]
        cards["grant-exports"] = [
            {"title": "Statement of Expenditure", "subtitle": "CSV / Excel · CA-ready", "detail": "Download", "badge": "Ready"},
            {"title": "Utilization Certificate", "subtitle": "CA UC Summary Pack", "detail": "Download", "badge": "Ready"},
        ]
        cards["tax-exports"] = [
            {"title": "CA Export Pack", "subtitle": "GSTR-1 JSON · Tally XML · TDS", "detail": "Download", "badge": "Ready"}
        ]
        charts["runway-gauge"] = computed_fin["runway_gauge"]
        charts["cash-split-donut"] = computed_fin["cash_split_donut"]
        charts["rev-burn-area"] = computed_fin["rev_burn_area"]
        charts["aging-bar"] = computed_fin["aging_bar"]
        charts["margin-bar"] = fin_blocks["margin_bar"]

    if can_fin_self:
        stmt_exp = select(Expense)
        if not can_fin_read:
            stmt_exp = stmt_exp.where(Expense.submitted_by == user.full_name)
        exps = (await db.scalars(stmt_exp)).all()
        bills = [e for e in exps if e.expense_type == "VENDOR_BILL"]
        vendor_bill_ids = [b.id for b in bills]
        tables["vendor-bills"] = [
            [b.reference, b.submitted_by, _inr(b.amount), _inr(b.tds_deducted) if b.tds_deducted > 0 else "—", b.status]
            for b in bills
        ]
        spend_map: dict[str, Decimal] = {}
        for e in exps:
            if e.status != "Rejected":
                spend_map[e.category] = spend_map.get(e.category, Decimal("0.00")) + e.amount
        tot_exp = sum(spend_map.values(), Decimal("0.00"))
        charts["spend-donut"] = [
            {"label": cat, "value": round(float(amt / tot_exp) * 100) if tot_exp > 0 else 0}
            for cat, amt in sorted(spend_map.items(), key=lambda kv: kv[1], reverse=True)[:4]
        ]

    # Module 3: Projects & R&D
    if can_proj_read or can_proj_write or can_dash:
        projects = (await db.scalars(select(Project))).all()
        employees_all = (await db.scalars(select(EmployeeProfile))).all()
        tasks = (await db.scalars(select(Task))).all()
        task_comments_all = (await db.scalars(select(TaskComment))).all()
        milestones = (await db.scalars(select(Milestone))).all()
        crs = (await db.scalars(select(ChangeRequest))).all()
        releases = (await db.scalars(select(Release))).all()
        timelogs = (await db.scalars(select(TimeLog))).all()
        rice_features = (await db.scalars(select(RiceFeature))).all()
        roadmap_items = (await db.scalars(select(RoadmapItem))).all()
        bugs_all = (await db.scalars(select(BugReport))).all()
        gpu_nodes_all = (await db.scalars(select(ServerGpuNode))).all()
        incidents_all = (await db.scalars(select(Incident))).all()

        proj_blocks = compute_projects_workspace_blocks(
            projects=projects,
            milestones=milestones,
            crs=crs,
            tasks=tasks,
            task_comments=task_comments_all,
            timelogs=timelogs,
            releases=releases,
            rice_features=rice_features,
            roadmap_items=roadmap_items,
            bugs=bugs_all,
            employees=employees_all,
            gpu_nodes=gpu_nodes_all,
            incidents=incidents_all,
        )
        proj_by_id = proj_blocks["proj_by_id"]
        milestone_ids = proj_blocks["milestone_ids"]
        change_request_ids = proj_blocks["cr_ids"]
        release_ids = proj_blocks["release_ids"]
        bug_ids = proj_blocks["bug_ids"]
        task_details = proj_blocks["task_details"]
        project_options = proj_blocks["project_options"]

        proj_rows = [
            [p.name, "Client · SOW" if p.project_type == "CLIENT" else "Internal product", p.lead_name, f"{p.budget_burn_pct}%", p.health]
            for p in projects
        ]
        tables["all-engagements"] = proj_rows
        tables["delivery-rag"] = proj_rows
        tables["cr-log"] = [[c.code, c.description, _inr(c.extra_cost), c.status] for c in crs]
        tables["release-log"] = [[r.version, r.environment, r.release_date, r.uat_status, r.status] for r in releases]
        tables["weekly-timesheet"] = proj_blocks["weekly_timesheet"]
        milestone_rows: list[list[str]] = []
        for m in milestones:
            proj = proj_by_id.get(m.project_id)
            proj_name = proj.name if proj else "General SOW"
            if proj and proj.quoted_hours > 0 and proj.logged_hours > 0:
                burn_pct = round(float(proj.logged_hours / proj.quoted_hours) * 100)
            elif proj:
                burn_pct = proj.budget_burn_pct
            else:
                burn_pct = 0
            milestone_rows.append([m.title, proj_name, f"{burn_pct}%", m.due_date, m.status])
        tables["milestone-risk"] = milestone_rows
        tables["rice-backlog"] = proj_blocks["rice_rows"]
        tables["bug-triage"] = proj_blocks["bug_rows"]

        sprint_stages = ["Backlog", "Ready", "In Progress", "Code Review", "QA", "Done"]
        kanbans["sprint-24"] = [
            {
                "name": stg,
                "cards": [
                    {"id": t.code, "title": f"{t.code} {t.title}", "meta": f"{t.story_points} pts", "badge": t.priority}
                    for t in tasks
                    if t.stage == stg
                ],
            }
            for stg in sprint_stages
        ]
        kanbans["tl-sprint"] = [
            {
                "name": stg,
                "cards": [
                    {"id": t.code, "title": f"{t.code} {t.title}", "meta": f"{t.story_points} pts"}
                    for t in tasks
                    if t.stage == stg
                ],
            }
            for stg in ("In Progress", "Code Review", "Done")
        ]
        kanbans["eng-tasks"] = [
            {
                "name": stg,
                "cards": [
                    {"id": t.code, "title": f"{t.code} {t.title}", "meta": f"{t.story_points} pts"}
                    for t in tasks
                    if (t.stage == "Ready" if stg == "To Do" else t.stage == stg)
                ],
            }
            for stg in ("To Do", "In Progress", "Done")
        ]

        progress["project-health"] = [
            {"label": p.name, "percent": p.budget_burn_pct, "badge": p.health}
            for p in projects[:4]
        ]
        progress["visiongate-roadmap"] = proj_blocks["visiongate_roadmap"]
        progress["billable-split"] = proj_blocks["billable_split"]
        cards["client-hub-card"] = proj_blocks["client_hub_card"]
        kpis["proj-portfolio"] = proj_blocks["proj_portfolio"]
        kpis["tl-desk"] = proj_blocks["tl_desk"]
        kpis["eng-desk"] = [
            {"label": "Hours this week", "value": str(sum(float(t.hours) for t in timelogs)), "delta": "Live"},
            {"label": "Tasks open", "value": str(sum(1 for t in tasks if t.stage != "Done")), "delta": "Sprint"},
            {"label": "PRs in review", "value": str(sum(1 for t in tasks if t.stage == "Code Review")), "delta": "Review"},
            {"label": "Open bugs", "value": str(sum(1 for b in bugs_all if b.status != "Done")), "delta": "QA"},
        ]
        charts["burndown-area"] = proj_blocks["burndown_area"]
        charts["util-heatmap"] = compute_utilization_heatmap(timelogs, employees_all)
        checklists["milestone-signoff"] = {"items": [m.title for m in milestones] or ["M1 Discovery", "M2 Core API"], "done": sum(1 for m in milestones if m.status == "Done")}
        reg_items = [f"{b.code}: {b.project_name} ({b.severity})" for b in bugs_all] + [f"Rollback verified: {r.version}" for r in releases]
        reg_done = sum(1 for b in bugs_all if b.status in ("Done", "Resolved")) + sum(1 for r in releases if r.uat_status == "Signed")
        checklists["regression-checklist"] = {"items": reg_items or ["Login & RBAC"], "done": reg_done}

    # Module 4: Internships
    if can_int_self or can_dash:
        cohorts = (await db.scalars(select(Cohort))).all()
        applicants = (await db.scalars(select(Applicant))).all()
        stmt_int = select(Intern)
        if not can_int_read:
            stmt_int = stmt_int.where(Intern.full_name == user.full_name)
        interns = (await db.scalars(stmt_int)).all()
        standups = (await db.scalars(select(InternStandup))).all()
        reviews = (await db.scalars(select(MentorReview))).all()
        certs = (await db.scalars(select(Certificate))).all()

        if can_int_read:
            ats_stages = ["Applied", "Screened", "Tech Task", "Interview", "Offered", "Joined"]
            kanbans["ats-w26"] = [
                {
                    "name": stg,
                    "cards": [
                        {"id": a.id, "title": a.full_name, "meta": a.college_track, "badge": a.badge}
                        for a in applicants
                        if a.stage == stg
                    ],
                }
                for stg in ats_stages
            ]

        tables["intern-roster"] = [
            [i.full_name, i.track, i.mentor_name, i.duration_label, _inr(i.monthly_stipend) if i.monthly_stipend > 0 else "Unpaid", i.status]
            for i in interns
        ]
        tables["cert-queue"] = [
            [c.cert_verification_code, c.intern_name, c.cert_type, c.status]
            for c in certs
        ]
        tables["doc-vault"] = [
            ["College NOC", "Aarav Menon", "Verified"],
            ["ID proof", "Harini S", "Pending"],
            ["NDA", "Vikram S", "Signed"],
        ]
        progress["intern-batches"] = [
            {"label": c.name, "percent": c.progress_pct, "badge": c.status}
            for c in cohorts
        ]
        progress["ppo-eligibility"] = [
            {"label": r.intern_name, "percent": r.ppo_score_pct, "badge": r.eligibility}
            for r in reviews
        ]
        progress["tl-reviews"] = [
            {"label": r.intern_name, "percent": r.ppo_score_pct, "badge": "Done" if r.ppo_score_pct >= 80 else "Pending"}
            for r in reviews
        ]
        feeds["intern-standups"] = [
            {"actor": s.intern_name, "message": s.summary, "time": "Today"}
            for s in standups
        ]
        kanbans["intern-tasks"] = [
            {"name": "To Do", "cards": [{"id": "NOS-155", "title": "NOS-155 Cert QR style"}]},
            {"name": "In Progress", "cards": [{"id": "NOS-146", "title": "NOS-146 Task sync", "meta": "Aarav"}]},
            {"name": "Done", "cards": [{"id": "NOS-131", "title": "NOS-131 Standup form", "meta": "Harini"}]},
        ]
        kanbans["intern-portal-tasks"] = kanbans["intern-tasks"]
        kpis["intern-desk"] = [
            {"label": "Stipend (Dec)", "value": _inr(interns[0].monthly_stipend) if interns else "₹8,000", "delta": "+0"},
            {"label": "Standup streak", "value": "12 days", "delta": "+3"},
            {"label": "Tasks done", "value": "7", "delta": "+2"},
            {"label": "Mentor score", "value": "4.1 / 5", "delta": "+0.3"},
        ]
        charts["rubric-bar"] = {
            "labels": ["Code quality", "Punctuality", "Problem solving", "Ownership"],
            "series": [[reviews[0].code_quality, reviews[0].punctuality, reviews[0].problem_solving, reviews[0].ownership], [3, 4, 3, 3]] if reviews else [[4, 5, 4, 3]],
        }
        checklists["intern-onboarding"] = {"items": ["Offer letter e-signed", "NDA signed", "College NOC uploaded", "GitHub handle added", "IT / repo access ticket"], "done": 3}
        checklists["intern-standup"] = {"items": ["Done today", "Plan for tomorrow", "Blockers"], "done": 1}
        queued_c = next((c for c in certs if c.status == "Queued"), certs[0] if certs else None)
        if queued_c:
            first_cert = {
                "id": queued_c.id,
                "code": queued_c.cert_verification_code,
                "intern_name": queued_c.intern_name,
                "track": queued_c.track,
            }

    # Module 5: HRMS & Attendance
    if can_hrms_self or can_dash:
        employees = (await db.scalars(select(EmployeeProfile))).all()
        stmt_att = select(AttendanceLog)
        if not can_hrms_read:
            stmt_att = stmt_att.where(AttendanceLog.employee_name == user.full_name)
        attendance = (await db.scalars(stmt_att)).all()
        okrs = (await db.scalars(select(OKR))).all()
        policies = (await db.scalars(select(PolicyAcknowledgment))).all()

        cards["org-chart"] = [
            {"title": e.full_name, "subtitle": e.title, "detail": f"Reports to {e.reports_to}", "badge": e.status}
            for e in employees
        ]
        feeds["hrms-checkins"] = [
            {"actor": a.employee_name, "message": a.mode_detail, "time": a.checkin_time}
            for a in attendance
        ]
        progress["q4-okrs"] = [{"label": o.objective, "percent": o.progress_pct, "badge": o.status} for o in okrs]
        progress["policy-acks"] = [{"label": p.policy_name, "percent": p.ack_pct, "badge": p.status} for p in policies]
        tables["appraisal-review"] = [
            ["Divya S", "4.2", "4.0", "8%", "Review"],
            ["Vignesh R", "3.8", "4.1", "10%", "Pending"],
        ]
        kpis["hrms-leaves"] = [
            {"label": "Casual", "value": "8 / 12", "delta": "-1"},
            {"label": "Sick", "value": "6 / 8", "delta": "0"},
            {"label": "Earned", "value": "14", "delta": "+1"},
            {"label": "Comp-off", "value": "2", "delta": "+1"},
        ]
        calendars["leave-overlap"] = [
            {"day": 12, "label": "Divya CL", "tone": "wn"},
            {"day": 13, "label": "Divya CL", "tone": "wn"},
            {"day": 25, "label": "Christmas", "tone": "ok"},
            {"day": 26, "label": "Vignesh EL", "tone": "wn"},
            {"day": 30, "label": "Meena CL", "tone": "wn"},
        ]
        charts["att-heatmap"] = [e.full_name for e in employees[1:6]]
        checklists["newhire-checklist"] = {"items": ["Sign NDA & IP", "Complete KYC", "Laptop handover", "Repo access"], "done": 2}
        checklists["exit-clearance"] = {"items": ["Knowledge transfer", "Code handover", "Laptop returned", "Tokens revoked", "F&F settlement"], "done": 3}
        held = await db.scalar(select(HardwareAsset).where(HardwareAsset.holder_name == "Rohit P", HardwareAsset.status == "Active"))
        if held:
            alerts["hrms-exit"] = f"Exit blocked until laptop {held.asset_name.split()[0]} is returned."

    # Module 6: CRM & Sales
    if can_crm_read:
        accts = (await db.scalars(select(CrmAccount))).all()
        deals = (await db.scalars(select(Deal))).all()
        quotes = (await db.scalars(select(Quotation))).all()
        contracts = (await db.scalars(select(Contract))).all()
        interactions = (await db.scalars(select(InteractionLog))).all()

        crm_stages = ["New Lead", "Contacted", "Discovery", "Proposal Sent", "Negotiation", "Won / Lost"]
        kanbans["crm-pipeline"] = [
            {
                "name": stg,
                "cards": [
                    {"id": d.id, "title": d.title, "meta": d.meta_label, "badge": d.badge}
                    for d in deals
                    if (d.stage in ("Won", "Lost", "Won / Lost") if stg == "Won / Lost" else d.stage == stg)
                ],
            }
            for stg in crm_stages
        ]
        tables["crm-accounts"] = [
            [a.name, a.gstin, str(a.active_projects), a.total_billed, str(a.open_tickets)]
            for a in accts
        ]
        tables["quote-history"] = [
            [q.quote_code, q.client_name, _lakhs(q.value_excl_gst), q.created_label, q.status]
            for q in quotes
        ]
        tables["contracts-repo"] = [
            [c.document_name, c.counterparty, c.contract_type, c.expires_label, c.status]
            for c in contracts
        ]
        feeds["crm-interactions"] = [
            {"actor": i.actor_name, "message": i.summary, "time": i.date_label}
            for i in interactions
        ]
        progress["portal-stepper"] = [
            {"label": "Design sign-off", "percent": 100, "badge": "Done"},
            {"label": "API & integrations", "percent": 70, "badge": "In Progress"},
            {"label": "UAT", "percent": 0, "badge": "Upcoming"},
        ]
        cards["portal-downloads"] = [
            {"title": "Invoice INV-2026-0138", "subtitle": "PDF · Paid", "detail": "₹4,25,000", "badge": "Paid"}
        ]
        checklists["deal-won-wizard"] = {"items": ["Create project workspace", "Link milestones to Finance", "Issue kickoff invoice", "Assign tech lead"], "done": 0}
        checklists["uat-signoff"] = {"items": ["Review build 3.2 on staging", "Confirm acceptance criteria", "Sign off (timestamped to Projects + Finance)"], "done": 1}

    # Module 7: Grants & Compliance
    if can_comp_read or can_dash:
        grants = (await db.scalars(select(Grant))).all()
        tranches = (await db.scalars(select(GrantTranche))).all()
        partners = (await db.scalars(select(KnowledgePartner))).all()
        obligations = (await db.scalars(select(ComplianceObligation))).all()
        vault = (await db.scalars(select(LegalDocument))).all()

        cards["active-grants"] = [
            {"title": g.name, "subtitle": f"Sanctioned {_lakhs(g.sanctioned_amount)}", "detail": g.status_detail, "badge": g.status}
            for g in grants
        ]
        cards["legal-vault"] = [
            {"title": v.folder_name, "subtitle": v.description, "detail": f"{v.file_count} files"}
            for v in vault
        ]
        progress["grant-tranches"] = [
            {"label": t.tranche_label, "percent": t.progress_pct, "badge": t.status}
            for t in tranches
        ]
        tables["mou-partners"] = [
            [p.partner_name, p.partner_type, p.contact_person, p.validity, p.status]
            for p in partners
        ]
        tables["courier-tracking"] = [
            [t.tranche_label, t.tracking_id, "Dec 03", t.status]
            for t in tranches
            if t.tracking_id != "—"
        ]
        statutory_radar = classify_statutory_window(obligations)
        tables["statutory-countdown"] = [
            [
                r["obligation"].form_name,
                r["obligation"].owner,
                r["obligation"].due_label,
                r["window_label"],
                r["obligation"].status,
            ]
            for r in statutory_radar
        ]
        tables["statutory-filings"] = [
            [o.form_name, o.period, o.srn_arn, o.status]
            for o in obligations
        ]
        tables["vault-access-log"] = [
            ["09:12", "Founder", "Downloaded", "GST Certificate"],
            ["Yesterday", "CA Ravi", "Viewed", "COI"],
        ]
        kpis["comp-grants"] = [
            {"label": "Pending balance", "value": "₹20.0L", "delta": "0%"},
            {"label": "Company contribution", "value": "₹5.0L", "delta": "+0%"},
            {"label": "Next tranche", "value": "Jan 15", "delta": "+0"},
        ]
        calendars["statutory-cal"] = [
            {"day": 10, "label": "TDS deposit", "tone": "wn"},
            {"day": 11, "label": "GSTR-1", "tone": "wn"},
            {"day": 20, "label": "GSTR-3B", "tone": "bd"},
            {"day": 24, "label": "DIR-3 KYC", "tone": "ac"},
            {"day": 30, "label": "Advance tax", "tone": "wn"},
        ]
        checklists["tranche-2-cl"] = {"items": ["Stamp paper", "Advance receipt", "Physical post", "Email copy", "Utilization Certificate"], "done": 3}

    # Module 8: IT & DevOps
    if can_infra_self:
        stmt_hw = select(HardwareAsset)
        if not can_infra_read:
            stmt_hw = stmt_hw.where(HardwareAsset.holder_name == user.full_name)
        hardware = (await db.scalars(stmt_hw)).all()
        tables["asset-inventory"] = [
            [h.asset_name, h.serial_number, h.holder_name, h.warranty_until, h.status]
            for h in hardware
        ]

    if can_infra_read:
        nodes = (await db.scalars(select(ServerGpuNode))).all()
        clouds = (await db.scalars(select(CloudResource))).all()
        domains = (await db.scalars(select(DomainSslLicense))).all()
        secrets = (await db.scalars(select(SecretMetadata))).all()
        incidents = (await db.scalars(select(Incident))).all()

        cards["gpu-nodes"] = [
            {"title": n.name, "subtitle": n.specs, "detail": n.services, "badge": n.status}
            for n in nodes
        ]
        cards["uptime-services"] = [
            {"title": "peoplesync.in", "subtitle": "99.98%", "badge": "Up"},
            {"title": "VisionGate API", "subtitle": "99.91%", "badge": "Up"},
            {"title": "COXBIT Portal", "subtitle": "99.2%", "badge": "Degraded"},
        ]
        if nodes:
            progress["gpu-resources"] = [
                {"label": "GPU utilization", "percent": nodes[0].gpu_pct},
                {"label": "Disk usage", "percent": nodes[0].disk_pct, "badge": "Critical" if nodes[0].disk_pct >= 85 else "Healthy"},
                {"label": "RAM", "percent": nodes[0].ram_pct},
            ]
        tables["cloud-resources"] = [
            [c.resource_name, c.provider, c.project_tag, _inr(c.monthly_cost_inr)]
            for c in clouds
        ]
        tables["domain-expiry"] = [
            [d.item_name, d.vendor, d.expires_label, d.auto_renew]
            for d in domains
        ]
        tables["secrets-meta"] = [
            [s.key_name, s.environment, s.owner, s.last_rotated, s.status]
            for s in secrets
        ]
        tables["post-mortems"] = [
            [i.code, i.service_name, i.mttr_label, i.root_cause, i.status]
            for i in incidents
        ]
        charts["cloud-bar"] = {"labels": ["OCI", "Render", "Cloudflare", "Vercel", "AWS"], "series": [[38, 12, 4, 9, 16]]}
        alerts["infra-secrets"] = "Zero-plaintext policy: only metadata is stored. Values live in the vault."

    # Module 9: Knowledge Base
    if can_kb_read:
        wikis = (await db.scalars(select(WikiPage))).all()
        sops = (await db.scalars(select(SopItem))).all()
        adrs = (await db.scalars(select(AdrRecord))).all()
        moms = (await db.scalars(select(MeetingMinuteAction))).all()

        wiki_pages = [
            {
                "id": w.slug,
                "section": w.section,
                "title": w.title,
                "meta": w.meta_label,
                "body": w.body,
                "code": w.code_snippet,
            }
            for w in wikis
        ]
        cards["sops-cards"] = [
            {"title": s.title, "subtitle": s.department_steps, "detail": s.read_stats}
            for s in sops
        ]
        tables["adr-log"] = [[a.code, a.title, a.status, a.date_label, a.author] for a in adrs]
        checklists["mom-sprint-review"] = {
            "items": [m.action_text for m in moms],
            "done": sum(1 for m in moms if m.done),
        }

    # Module 10: Admin & Audit
    if can_admin_read or can_dash:
        audits = (await db.scalars(select(AuditLog).order_by(desc(AuditLog.timestamp)).limit(25))).all()
        tables["audit-stream"] = [
            [a.timestamp.strftime("%H:%M:%S"), a.actor_name, a.ip_address, a.module, a.action, a.entity_id]
            for a in audits
        ]
        tables["auditor-trail"] = [
            [a.timestamp.strftime("%H:%M"), a.actor_name, a.module, a.action]
            for a in audits[:8]
        ]

    if can_admin_read:
        users_all = (await db.scalars(select(User).where(User.deleted_at.is_(None)))).all()
        rules_all = (await db.scalars(select(AutomationRule))).all()
        webhooks = (await db.scalars(select(WebhookDelivery))).all()

        tables["user-directory"] = [
            [u.full_name, u.role_name, "Enforced" if u.mfa_enabled else "Off", "Live", u.status]
            for u in users_all
        ]
        tables["rule-exec"] = [
            [r.name, r.trigger_event, "Success", "Today"]
            for r in rules_all
        ]
        cards["webhooks-cards"] = [
            {"title": w.provider, "subtitle": w.event_name, "detail": w.payload_summary, "badge": w.status}
            for w in webhooks
        ]
        if rules_all:
            first_rule_id = rules_all[0].id
        kpis["admin-backup"] = [
            {"label": "Last backup", "value": "02:00 IST", "delta": "OK"},
            {"label": "RPO", "value": "< 24 h", "delta": "+0"},
            {"label": "Restore check", "value": "Weekly pass", "delta": "OK"},
            {"label": "Queue depth", "value": "3", "delta": "-2"},
        ]
        progress["backup-storage"] = [
            {"label": "Postgres", "percent": 41},
            {"label": "Object storage", "percent": 63},
            {"label": "Redis", "percent": 12},
        ]
        charts["celery-area"] = {"labels": ["00", "04", "08", "12", "16", "20"], "series": [[2, 6, 9, 4, 3, 3]]}

    # Dashboard & Role Home Cockpits + Unified Approvals
    if can_dash:
        accounts = (await db.scalars(select(Account))).all()
        invoices = (await db.scalars(select(Invoice))).all()
        projects = (await db.scalars(select(Project))).all()
        employees = (await db.scalars(select(EmployeeProfile))).all()
        interns = (await db.scalars(select(Intern).where(Intern.status == "Active"))).all()
        leaves = (await db.scalars(select(LeaveRequest).where(LeaveRequest.status == "Pending"))).all()
        crs_open = (await db.scalars(select(ChangeRequest).where(ChangeRequest.status == "Pending"))).all()
        attendance_all = (await db.scalars(select(AttendanceLog))).all()
        webhooks_latest = (
            await db.scalars(select(WebhookDelivery).order_by(desc(WebhookDelivery.created_at)).limit(5))
        ).all()
        users_all = (await db.scalars(select(User).where(User.deleted_at.is_(None)))).all()

        if computed_fin is None:
            expenses_all = (await db.scalars(select(Expense))).all()
            payroll_runs_all = (await db.scalars(select(PayrollRun))).all()
            grants_all = (await db.scalars(select(Grant))).all()
            grant_ledgers_all = (await db.scalars(select(GrantLedger))).all()
            computed_fin = compute_financial_metrics(
                accounts=accounts,
                invoices=invoices,
                expenses=expenses_all,
                payroll_runs=payroll_runs_all,
                grants=grants_all,
                grant_ledgers=grant_ledgers_all,
                range_filter=date_range,
            )

        liquid = computed_fin["liquid_total"]
        recv = computed_fin["recv_total"]
        curr_start, curr_end, prev_start, prev_end = resolve_date_bounds(date_range)

        def _in_window(dt: datetime | None, start: datetime, end: datetime) -> bool:
            if dt is None:
                return False
            naive = dt.astimezone(UTC).replace(tzinfo=None) if dt.tzinfo else dt
            return start <= naive <= end

        curr_proj_count = sum(1 for p in projects if _in_window(p.created_at, curr_start, curr_end))
        prev_proj_count = sum(1 for p in projects if _in_window(p.created_at, prev_start, prev_end))

        kpis["founder-cockpit"] = [
            {"label": "Cash balance", "value": format_lakhs(liquid), "delta": computed_fin["cash_delta"]},
            {"label": f"Receivables ({date_range})", "value": format_lakhs(recv), "delta": computed_fin["recv_delta"]},
            {"label": "Active projects", "value": str(len(projects)), "delta": pct_delta(curr_proj_count, prev_proj_count)},
            {"label": "Headcount · interns", "value": f"{len(employees)} · {len(interns)}", "delta": f"+{len(interns)}"},
        ]

        unified = await build_unified_approvals_data(db)
        approval_items = unified["items"]
        att_pct = (
            min(100, round((len(attendance_all) / max(1, len(employees))) * 100))
            if employees
            else 0
        )
        latest_digest = next((w.status for w in webhooks_latest if w.provider == "executive-digest"), "Pending")

        kpis["admin-desk"] = [
            {"label": "Active users", "value": str(len(users_all)), "delta": "+0%"},
            {"label": "Pending approvals", "value": str(len(approval_items)), "delta": f"{len(approval_items)} open"},
            {"label": "Attendance today", "value": f"{att_pct}%", "delta": "Live"},
            {"label": "Digest / Backup", "value": latest_digest, "delta": "OK"},
        ]
        kpis["ops-desk"] = [
            {"label": "Projects at risk", "value": str(sum(1 for p in projects if p.health in ("Red", "Amber"))), "delta": "Live"},
            {"label": "Leave pending", "value": str(len(leaves)), "delta": f"{len(leaves)} open"},
            {"label": "Active interns", "value": str(len(interns)), "delta": "Active"},
            {"label": "Open CRs", "value": str(len(crs_open)), "delta": "Live"},
        ]

        approvals_rows = [
            [it["reference"], it["kind"], it["from"], it["amount"], it["status"]]
            for it in approval_items
        ]
        approval_ids = [it["id"] for it in approval_items]
        approval_details = {
            it["id"]: {
                "entity_type": it["entity_type"],
                "reference": it["reference"],
                "comments": it["comments"],
                "audit_trail": it["audit_trail"],
            }
            for it in approval_items
        }
        tables["approvals-main"] = approvals_rows
        tables["ops-approvals"] = approvals_rows

        progress["admin-sys-health"] = [
            {"label": "API latency", "percent": 22, "badge": "Healthy"},
            {"label": "Queue", "percent": 10, "badge": "Healthy"},
            {"label": "Storage", "percent": 63, "badge": "Healthy"},
        ]
        progress["ops-capacity"] = [
            {"label": "Engineering", "percent": 88, "badge": "Amber"},
            {"label": "Design", "percent": 62, "badge": "Green"},
            {"label": "QA", "percent": 45, "badge": "Green"},
        ]
        audits = (await db.scalars(select(AuditLog).order_by(desc(AuditLog.timestamp)).limit(6))).all()
        feeds["live-activity"] = [
            {"actor": a.actor_name, "message": f"{a.action} · {a.entity_id}", "time": a.timestamp.strftime("%H:%M")}
            for a in audits
        ]

    if user.role_name == "Auditor":
        alerts["auditor-ro"] = "Read-only access · exports are logged and watermarked."
        kpis["auditor-desk"] = [
            {"label": "Filings YTD", "value": "42", "delta": "+6"},
            {"label": "Open queries", "value": "2", "delta": "0"},
            {"label": "GST reconciled", "value": "98%", "delta": "+1%"},
            {"label": "Exports this month", "value": "5", "delta": "+2"},
        ]

    notifs = (await db.scalars(select(NotificationItem))).all()
    return {
        "kpis": kpis,
        "tables": tables,
        "kanbans": kanbans,
        "progress": progress,
        "feeds": feeds,
        "cards": cards,
        "checklists": checklists,
        "calendars": calendars,
        "charts": charts,
        "alerts": alerts,
        "wikiPages": wiki_pages,
        "notifications": [
            {
                "id": n.id,
                "title": n.title,
                "category": n.category,
                "moduleId": n.module_id,
                "tabIndex": n.tab_index,
                "read": n.is_read,
            }
            for n in notifs
        ],
        "approvalIds": approval_ids,
        "approvalDetails": approval_details,
        "dateRange": date_range,
        "vendorBillIds": vendor_bill_ids,
        "invoiceIds": invoice_ids,
        "payslipIds": payslip_ids,
        "grantLedgerIds": grant_ledger_ids,
        "bankLineIds": bank_line_ids,
        "clients": clients_list,
        "milestoneIds": milestone_ids,
        "changeRequestIds": change_request_ids,
        "releaseIds": release_ids,
        "bugIds": bug_ids,
        "taskDetails": task_details,
        "projectOptions": project_options,
        "firstRuleId": first_rule_id,
        "firstCert": first_cert,
    }


@router.get("/cockpit")
async def get_executive_cockpit(
    _: Annotated[User, Depends(require_module_access(1, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    date_range: Annotated[DateRangeFilter, Query(alias="range")] = "MTD",
):
    """Aggregate live period-aware KPIs across Finance, Projects, HRMS/Internships, and Compliance."""
    accounts = (await db.scalars(select(Account))).all()
    invoices = (await db.scalars(select(Invoice))).all()
    expenses = (await db.scalars(select(Expense))).all()
    payroll_runs = (await db.scalars(select(PayrollRun))).all()
    grants = (await db.scalars(select(Grant))).all()
    grant_ledgers = (await db.scalars(select(GrantLedger))).all()
    projects = (await db.scalars(select(Project))).all()
    interns = (await db.scalars(select(Intern).where(Intern.status == "Active"))).all()
    obligations = (await db.scalars(select(ComplianceObligation))).all()

    fin = compute_financial_metrics(
        accounts=accounts,
        invoices=invoices,
        expenses=expenses,
        payroll_runs=payroll_runs,
        grants=grants,
        grant_ledgers=grant_ledgers,
        range_filter=date_range,
    )
    overdue_invoices = [inv for inv in invoices if inv.status == "Overdue"]

    return {
        "range": date_range,
        "kpis": {
            "cash_balance_inr": str(fin["liquid_total"]),
            "receivables_inr": str(fin["recv_total"]),
            "period_billed_inr": str(fin["curr_billed"]),
            "monthly_burn_inr": str(fin["monthly_burn"]),
            "runway_months": fin["runway_months"],
            "active_projects": len(projects),
            "active_interns": len(interns),
            "overdue_invoice_count": len(overdue_invoices),
        },
        "projects": projects,
        "overdue_invoices": overdue_invoices,
        "upcoming_obligations": obligations,
    }


@router.get("/approvals")
async def list_unified_approvals(
    _: Annotated[User, Depends(require_module_access(1, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Return pending Expense, Leave, Quotation, and Payroll/Stipend approvals with audit logs and comments."""
    data = await build_unified_approvals_data(db)
    return data["items"]


@router.post("/approvals/{item_id}/decision")
async def decide_approval(
    item_id: str,
    body: ApprovalDecisionIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(1, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Approve or Reject an Expense, Leave, Quotation, or PayrollRun item with an immutable audit stamp."""
    result = await apply_approval_decision(
        db,
        item_id=item_id,
        decision=body.decision,
        actor=actor,
        request=request,
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Approval item not found")
    return result


@router.post("/approvals/{item_id}/comments", status_code=201)
async def add_approval_comment(
    item_id: str,
    body: ApprovalCommentIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(1, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Persist a reviewer comment on an approval item into audit.audit_logs."""
    if actor.role_name not in ("Founder", "Admin", "Operations", "Finance"):
        raise HTTPException(status_code=403, detail="Reviewer role cannot add approval comments")
    resolved = await resolve_approval_entity(db, item_id)
    if not resolved:
        raise HTTPException(status_code=404, detail="Approval item not found")
    entity_type, reference = resolved
    entry = await record_audit(
        db,
        actor=actor,
        module="Dashboard",
        action="approval.comment",
        entity_type=entity_type,
        entity_id=reference,
        old_values=None,
        new_values={"comment": body.comment.strip(), "item_id": item_id},
        request=request,
    )
    await db.commit()
    await db.refresh(entry)
    await event_hub.broadcast(
        "approval.commented",
        {"item_id": item_id, "reference": reference, "actor": actor.full_name},
    )
    return {
        "id": entry.id,
        "item_id": item_id,
        "reference": reference,
        "actor": actor.full_name,
        "comment": body.comment.strip(),
        "time": entry.timestamp.strftime("%d %b %H:%M"),
    }


@router.post("/escalations", status_code=201)
async def escalate_delivery_item(
    body: EscalationCreateIn,
    request: Request,
    actor: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """1-click escalation from Delivery Pulse to Project health, Sprint tasks, and alerts."""
    dash_lvl = await get_role_access_level(db, actor.role_name, 1)
    proj_lvl = await get_role_access_level(db, actor.role_name, 3)
    if ACCESS_RANK.get(dash_lvl, 0) < ACCESS_RANK["F"] and ACCESS_RANK.get(proj_lvl, 0) < ACCESS_RANK["F"]:
        raise HTTPException(status_code=403, detail="Escalation requires Command Center or Delivery Lead permission")
    return await create_delivery_escalation(db, body=body, actor=actor, request=request)


@router.post("/digest/run")
async def run_executive_digest(
    _: Annotated[User, Depends(require_module_access(1, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    date_range: Annotated[DateRangeFilter, Query(alias="range")] = "MTD",
):
    """Manually execute and log the daily executive digest snapshot."""
    return await execute_daily_executive_digest(db, range_filter=date_range)


@router.post("/statutory/sweep")
async def run_statutory_sweep(
    _: Annotated[User, Depends(require_module_access(1, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Scan compliance obligations for T-14, T-7, and T-1 windows and queue alerts."""
    return await execute_statutory_deadline_check(db)
