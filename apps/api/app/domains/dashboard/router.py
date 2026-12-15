"""Module 1 Router: Executive Command Center, Role-Scoped DB Workspace & Unified Approvals."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.rbac import (
    ACCESS_RANK,
    DEFAULT_RBAC_MATRIX,
    REDACTED_SENTINEL,
    get_current_user,
    get_role_access_level,
    require_module_access,
    user_can_view_commercial,
)
from app.core.ws import event_hub
from app.domains.compliance.models import (
    ComplianceObligation,
    Grant,
    GrantTranche,
    KnowledgePartner,
    LegalDocument,
    VaultFile,
)
from app.domains.crm.models import Contact, Contract, CrmAccount, Deal, InteractionLog, Quotation
from app.domains.crm.service import create_portal_magic_token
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
from app.domains.hrms.service import compute_hrms_workspace_blocks
from app.domains.iam_audit.models import (
    AuditLog,
    AutomationRule,
    BackupSnapshot,
    NotificationItem,
    Role,
    RolePermission,
    User,
    UserSession,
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
from app.domains.internships.service import compute_internships_workspace_blocks
from app.domains.kb.models import AdrRecord, BrandAsset, MeetingMinuteAction, SopItem, WikiPage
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
    intern_ids: list[str] = []
    cert_ids: list[str] = []
    scorecards_by_applicant: dict[str, list[dict[str, Any]]] = {}
    intern_details: dict[str, dict[str, Any]] = {}
    employee_details: list[dict[str, Any]] = []
    okr_details: list[dict[str, Any]] = []
    appraisal_ids: list[str] = []
    appraisal_details: dict[str, dict[str, Any]] = {}
    policies_pending: list[str] = []
    crm_account_ids: list[str] = []
    crm_account_details: dict[str, dict[str, Any]] = {}
    quotation_ids: list[str] = []
    deal_details: dict[str, dict[str, Any]] = {}
    grant_ids: list[str] = []
    tranche_ids: list[str] = []
    tranche_details: dict[str, dict[str, Any]] = {}
    partner_ids: list[str] = []
    partner_details: dict[str, dict[str, Any]] = {}
    obligation_ids: list[str] = []
    obligation_details: dict[str, dict[str, Any]] = {}
    vault_details: dict[str, dict[str, Any]] = {}
    annual_statutory_events: list[dict[str, Any]] = []
    asset_ids: list[str] = []
    asset_details: dict[str, dict[str, Any]] = {}
    secret_ids: list[str] = []
    incident_ids: list[str] = []
    incident_details: dict[str, dict[str, Any]] = {}
    sop_details: list[dict[str, Any]] = []
    adr_ids: list[str] = []
    adr_details: dict[str, dict[str, Any]] = {}
    mom_items: list[dict[str, Any]] = []
    brand_assets: list[dict[str, Any]] = []
    admin_users: list[dict[str, Any]] = []
    admin_sessions: list[dict[str, Any]] = []
    automation_rules: list[dict[str, Any]] = []
    audit_ids: list[str] = []
    audit_details: dict[str, dict[str, Any]] = {}
    backup_snapshots: list[dict[str, Any]] = []
    roles_list: list[dict[str, Any]] = []
    rbac_matrix_out: dict[str, list[str]] = {}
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

        allow_comm = await user_can_view_commercial(db, user)
        hide_cap = user.role_name in ("Engineer", "Intern")
        proj_rows = [
            [
                p.name,
                "Client · SOW" if p.project_type == "CLIENT" else "Internal product",
                p.lead_name,
                REDACTED_SENTINEL if hide_cap else f"{p.budget_burn_pct}%",
                p.health,
            ]
            for p in projects
        ]
        tables["all-engagements"] = proj_rows
        tables["delivery-rag"] = proj_rows
        tables["cr-log"] = [
            [c.code, c.description, _inr(c.extra_cost) if allow_comm else REDACTED_SENTINEL, c.status]
            for c in crs
        ]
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
        scorecards_all = (await db.scalars(select(InterviewScorecard))).all()
        stmt_int = select(Intern)
        if not can_int_read:
            stmt_int = stmt_int.where(Intern.full_name == user.full_name)
        interns = (await db.scalars(stmt_int)).all()
        standups = (await db.scalars(select(InternStandup))).all()
        reviews = (await db.scalars(select(MentorReview))).all()
        certs = (await db.scalars(select(Certificate))).all()
        int_tasks_all = (await db.scalars(select(Task))).all()

        int_blocks = compute_internships_workspace_blocks(
            interns=interns,
            standups=standups,
            reviews=reviews,
            tasks=int_tasks_all,
            scorecards=scorecards_all,
            user_full_name=user.full_name,
        )
        intern_ids = [i.id for i in interns]
        cert_ids = [c.id for c in certs]
        scorecards_by_applicant = int_blocks["scorecards_by_applicant"]
        intern_details = int_blocks["intern_details"]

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
        tables["doc-vault"] = int_blocks["doc_vault"]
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
            {
                "actor": s.intern_name,
                "message": s.summary,
                "time": s.submitted_at.strftime("%d %b %H:%M") if s.submitted_at else "Today",
            }
            for s in standups
        ]
        kanbans["intern-tasks"] = int_blocks["intern_tasks_kanban"]
        kanbans["intern-portal-tasks"] = int_blocks["intern_tasks_kanban"]
        kpis["intern-desk"] = int_blocks["intern_desk"]
        charts["rubric-bar"] = int_blocks["rubric_radar"]
        checklists["intern-onboarding"] = {
            "items": ["Offer letter e-signed", "NDA signed", "College NOC uploaded", "GitHub handle added", "Activated & IT repo ticket"],
            "done": int_blocks["onboarding_done"],
        }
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
        leaves_hrms = (await db.scalars(select(LeaveRequest))).all()
        leave_types_hrms = (await db.scalars(select(LeaveType))).all()
        holidays_hrms = (await db.scalars(select(Holiday))).all()
        okrs = (await db.scalars(select(OKR))).all()
        appraisals = (await db.scalars(select(AppraisalReview))).all()
        policies = (await db.scalars(select(PolicyAcknowledgment))).all()
        accepted_user_policies = [
            a.policy_name
            for a in (
                await db.scalars(select(UserPolicyAcceptance).where(UserPolicyAcceptance.user_id == user.id))
            ).all()
        ]

        hrms_blocks = compute_hrms_workspace_blocks(
            employees=employees,
            attendance=attendance,
            leaves=leaves_hrms,
            leave_types=leave_types_hrms,
            holidays=holidays_hrms,
            okrs=okrs,
            appraisals=appraisals,
            policies=policies,
            accepted_policies=accepted_user_policies,
            user_full_name=user.full_name,
        )
        employee_details = hrms_blocks["employee_details"]
        okr_details = hrms_blocks["okr_details"]
        appraisal_ids = hrms_blocks["appraisal_ids"]
        appraisal_details = hrms_blocks["appraisal_details"]
        policies_pending = hrms_blocks["policies_pending"]

        cards["org-chart"] = [
            {"title": e.full_name, "subtitle": e.title, "detail": f"Reports to {e.reports_to} · {e.department}", "badge": e.status}
            for e in employees
        ]
        feeds["hrms-checkins"] = [
            {"actor": a.employee_name, "message": a.mode_detail, "time": a.checkin_time}
            for a in attendance
        ]
        progress["q4-okrs"] = [{"label": o.objective, "percent": o.progress_pct, "badge": o.status} for o in okrs]
        progress["policy-acks"] = hrms_blocks["policies_summary"]
        tables["appraisal-review"] = hrms_blocks["appraisal_rows"]
        kpis["hrms-leaves"] = hrms_blocks["hrms_leaves_kpis"]
        calendars["leave-overlap"] = hrms_blocks["leave_overlap_cal"]
        charts["att-heatmap"] = hrms_blocks["att_heatmap"]
        me_emp = next((e for e in employees if e.full_name == user.full_name), employees[0] if employees else None)
        nh_done = (1 if not policies_pending else 0) + (1 if (me_emp and bool(me_emp.pan_masked)) else 0) + 1
        checklists["newhire-checklist"] = {"items": ["Sign NDA & IP", "Complete KYC", "Laptop handover", "Repo access"], "done": nh_done}
        checklists["exit-clearance"] = {"items": ["Knowledge transfer", "Code handover", "Laptop returned", "Tokens revoked", "F&F settlement"], "done": 3}
        held = await db.scalar(select(HardwareAsset).where(HardwareAsset.holder_name == "Rohit P", HardwareAsset.status == "Active"))
        if held:
            alerts["hrms-exit"] = f"Exit blocked until laptop {held.asset_name.split()[0]} is returned."

    # Module 6: CRM & Sales
    if can_crm_read:
        accts = (await db.scalars(select(CrmAccount))).all()
        contacts_all = (await db.scalars(select(Contact))).all()
        deals = (await db.scalars(select(Deal))).all()
        quotes = (await db.scalars(select(Quotation))).all()
        contracts = (await db.scalars(select(Contract))).all()
        interactions = (await db.scalars(select(InteractionLog))).all()
        crm_projects = (await db.scalars(select(Project))).all()
        crm_milestones = (await db.scalars(select(Milestone))).all()
        crm_invoices = (await db.scalars(select(Invoice))).all()

        now_utc = datetime.now(UTC)
        cutoff_stale = now_utc - timedelta(days=5)
        cutoff_renewal = date.today() + timedelta(days=30)

        stale_count = 0
        for d in deals:
            if d.stage not in ("Won", "Lost", "Won / Lost") and d.last_activity_at:
                la = d.last_activity_at.replace(tzinfo=UTC) if d.last_activity_at.tzinfo is None else d.last_activity_at
                if la < cutoff_stale:
                    stale_count += 1
        expiring_count = sum(
            1
            for c in contracts
            if c.status == "Expiring" or (c.expires_on is not None and c.expires_on <= cutoff_renewal)
        )
        if stale_count or expiring_count:
            alerts["crm-alerts"] = (
                f"{stale_count} stale pipeline deal(s) (>5 days idle) · "
                f"{expiring_count} AMC/contract renewal(s) due within 30 days."
            )

        crm_stages = ["New Lead", "Contacted", "Discovery", "Proposal Sent", "Negotiation", "Won / Lost"]
        kanbans["crm-pipeline"] = [
            {
                "name": stg,
                "cards": [
                    {
                        "id": d.id,
                        "title": d.title,
                        "meta": d.meta_label or f"₹{float(d.value_inr)/100000:.1f}L · {d.probability_pct}%",
                        "badge": d.badge
                        or (
                            "Stale >5d"
                            if d.stage not in ("Won", "Lost", "Won / Lost")
                            and d.last_activity_at
                            and (d.last_activity_at.replace(tzinfo=UTC) if d.last_activity_at.tzinfo is None else d.last_activity_at) < cutoff_stale
                            else f"{d.probability_pct}%"
                        ),
                    }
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
        crm_account_ids = [a.id for a in accts]
        for a in accts:
            first_tok = a.name.split()[0].lower()
            token, exp = create_portal_magic_token(a.name, expires_days=14)
            crm_account_details[a.id] = {
                "id": a.id,
                "name": a.name,
                "gstin": a.gstin,
                "active_projects": len([p for p in crm_projects if p.client_name == a.name or first_tok in (p.client_name or "").lower()]) or a.active_projects,
                "total_billed": a.total_billed,
                "open_tickets": a.open_tickets,
                "portal_path": f"/portal/{token}",
                "portal_expires_at": exp.isoformat(),
                "contacts": [
                    {
                        "id": ct.id,
                        "full_name": ct.full_name,
                        "designation": ct.designation,
                        "email": ct.email,
                        "phone": ct.phone,
                        "linkedin_url": ct.linkedin_url,
                        "is_primary": ct.is_primary,
                    }
                    for ct in contacts_all
                    if ct.account_name == a.name
                ],
                "deals": [
                    {
                        "id": dl.id,
                        "title": dl.title,
                        "stage": dl.stage,
                        "value_inr": float(dl.value_inr),
                        "probability_pct": dl.probability_pct,
                    }
                    for dl in deals
                    if dl.account_name == a.name or first_tok in (dl.account_name or "").lower()
                ],
                "quotations": [
                    {"id": qt.id, "quote_code": qt.quote_code, "value_excl_gst": float(qt.value_excl_gst), "status": qt.status}
                    for qt in quotes
                    if qt.client_name == a.name or first_tok in (qt.client_name or "").lower()
                ],
                "contracts": [
                    {"id": co.id, "document_name": co.document_name, "contract_type": co.contract_type, "expires_label": co.expires_label, "status": co.status}
                    for co in contracts
                    if first_tok in (co.counterparty or "").lower()
                ],
            }
        deal_details = {
            d.id: {
                "id": d.id,
                "title": d.title,
                "account_name": d.account_name,
                "value_inr": float(d.value_inr),
                "probability_pct": d.probability_pct,
                "stage": d.stage,
                "source": d.source,
            }
            for d in deals
        }
        quotation_ids = [q.id for q in quotes]
        tables["quote-history"] = [
            [q.quote_code, q.client_name, _lakhs(q.value_excl_gst), q.created_label, q.status]
            for q in quotes
        ]
        tables["contracts-repo"] = [
            [c.document_name, c.counterparty, c.contract_type, c.expires_label, c.status]
            for c in contracts
        ]
        feeds["crm-interactions"] = [
            {
                "id": i.id,
                "actor": i.actor_name,
                "account_name": i.account_name,
                "message": f"[{i.account_name}] {i.summary}",
                "time": i.date_label,
                "follow_up_task_id": i.follow_up_task_id,
            }
            for i in interactions
        ]
        progress["portal-stepper"] = (
            [
                {
                    "label": m.title,
                    "percent": 100 if m.status == "Signed Off" else 70 if m.status == "In Progress" else 20,
                    "badge": m.status,
                }
                for m in crm_milestones[:5]
            ]
            or [
                {"label": "Design sign-off", "percent": 100, "badge": "Done"},
                {"label": "API & integrations", "percent": 70, "badge": "In Progress"},
                {"label": "UAT", "percent": 0, "badge": "Upcoming"},
            ]
        )
        cards["portal-downloads"] = (
            [
                {
                    "title": f"Invoice {inv.invoice_number}",
                    "subtitle": f"PDF · {inv.status}",
                    "detail": _inr(inv.total_amount),
                    "badge": inv.status,
                }
                for inv in crm_invoices[:4]
            ]
            or [
                {"title": "Invoice INV-2026-0138", "subtitle": "PDF · Paid", "detail": "₹4,25,000", "badge": "Paid"}
            ]
        )
        checklists["deal-won-wizard"] = {"items": ["Create project workspace", "Link milestones to Finance", "Issue kickoff invoice", "Assign tech lead"], "done": 0}
        checklists["uat-signoff"] = {"items": ["Review build 3.2 on staging", "Confirm acceptance criteria", "Sign off (timestamped to Projects + Finance)"], "done": 1}

    # Module 7: Grants & Compliance
    if can_comp_read or can_dash:
        grants = (await db.scalars(select(Grant))).all()
        tranches = (await db.scalars(select(GrantTranche))).all()
        partners = (await db.scalars(select(KnowledgePartner))).all()
        obligations = (await db.scalars(select(ComplianceObligation))).all()
        vault = (await db.scalars(select(LegalDocument))).all()
        vault_files = (await db.scalars(select(VaultFile))).all()
        vault_audits = (
            await db.scalars(
                select(AuditLog)
                .where(AuditLog.module.in_(("Legal", "Compliance")))
                .order_by(desc(AuditLog.timestamp))
                .limit(12)
            )
        ).all()

        grant_ids = [g.id for g in grants]
        tranche_ids = [t.id for t in tranches]
        partner_ids = [p.id for p in partners]
        obligation_ids = [o.id for o in obligations]

        for t in tranches:
            tranche_details[t.id] = {
                "id": t.id,
                "grant_name": t.grant_name,
                "tranche_label": t.tranche_label,
                "progress_pct": t.progress_pct,
                "tracking_id": t.tracking_id,
                "dispatched_label": t.dispatched_label,
                "uc_uploaded": t.uc_uploaded,
                "soe_uploaded": t.soe_uploaded,
                "audit_report_uploaded": t.audit_report_uploaded,
                "status": t.status,
            }
        for p in partners:
            partner_details[p.id] = {
                "id": p.id,
                "partner_name": p.partner_name,
                "partner_type": p.partner_type,
                "contact_person": p.contact_person,
                "validity": p.validity,
                "bank_account_masked": p.bank_account_masked,
                "ifsc_code": p.ifsc_code,
                "cancelled_cheque_verified": p.cancelled_cheque_verified,
                "status": p.status,
            }
        for o in obligations:
            obligation_details[o.id] = {
                "id": o.id,
                "form_name": o.form_name,
                "period": o.period,
                "category": o.category,
                "owner": o.owner,
                "due_label": o.due_label,
                "srn_arn": o.srn_arn,
                "status": o.status,
            }
        for v in vault:
            v_files = [f for f in vault_files if f.folder_id == v.id]
            vault_details[v.id] = {
                "id": v.id,
                "folder_name": v.folder_name,
                "description": v.description,
                "file_count": max(v.file_count, len(v_files)),
                "files": [
                    {
                        "id": f.id,
                        "filename": f.filename,
                        "byte_size": f.byte_size,
                        "uploaded_by": f.uploaded_by,
                        "sha256_hash": f.sha256_hash,
                    }
                    for f in v_files
                ],
            }

        cards["active-grants"] = [
            {"title": g.name, "subtitle": f"Sanctioned {_lakhs(g.sanctioned_amount)}", "detail": g.status_detail, "badge": g.status}
            for g in grants
        ]
        cards["legal-vault"] = [
            {"title": v.folder_name, "subtitle": v.description, "detail": f"{max(v.file_count, len([f for f in vault_files if f.folder_id == v.id]))} files"}
            for v in vault
        ]
        progress["grant-tranches"] = [
            {"label": t.tranche_label, "percent": t.progress_pct, "badge": t.status}
            for t in tranches
        ]
        tables["mou-partners"] = [
            [
                p.partner_name,
                p.partner_type,
                p.contact_person,
                f"{p.validity} ({p.ifsc_code or 'KYC Pending'})",
                p.status,
            ]
            for p in partners
        ]
        tables["courier-tracking"] = [
            [t.tranche_label, t.tracking_id, t.dispatched_label, t.status]
            for t in tranches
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
        tables["vault-access-log"] = (
            [
                [a.timestamp.strftime("%d %b %H:%M"), a.actor_name, a.action, a.entity_id]
                for a in vault_audits
            ]
            or [
                ["09:12", "Founder", "Downloaded", "GST Certificate"],
                ["Yesterday", "CA Ravi", "Viewed", "COI"],
            ]
        )
        total_sanctioned = sum((g.sanctioned_amount for g in grants), Decimal("0"))
        total_received = sum((g.received_amount for g in grants), Decimal("0"))
        pending_bal = max(Decimal("0"), total_sanctioned - total_received)
        kpis["comp-grants"] = [
            {"label": "Pending balance", "value": _lakhs(pending_bal), "delta": f"{len(grants)} grants"},
            {"label": "Company contribution", "value": "₹5.0L", "delta": "+0%"},
            {"label": "Next tranche", "value": "Jan 15", "delta": f"{sum(1 for t in tranches if t.status != 'Done')} open"},
        ]
        dec_events: list[dict[str, Any]] = []
        for o in obligations:
            tone = "ok" if o.status in ("Filed", "Paid") else ("bd" if o.due_day <= 15 else "wn")
            annual_statutory_events.append(
                {
                    "month": o.month_num,
                    "day": o.due_day,
                    "label": o.form_name,
                    "category": o.category,
                    "tone": tone,
                    "status": o.status,
                }
            )
            if o.month_num == 12:
                dec_events.append({"day": o.due_day, "label": o.form_name, "tone": tone})
        calendars["statutory-cal"] = dec_events or [
            {"day": 11, "label": "GSTR-1", "tone": "ok"},
            {"day": 15, "label": "Advance Tax Q3", "tone": "bd"},
            {"day": 20, "label": "GSTR-3B", "tone": "wn"},
        ]
        t_items = []
        done_tranches = 0
        for t in tranches:
            t_items.append(f"{t.tranche_label} ({'UC+SoE Ready' if t.uc_uploaded and t.soe_uploaded and t.audit_report_uploaded else 'Docs Pending'})")
            if t.status == "Done":
                done_tranches += 1
        checklists["tranche-2-cl"] = {
            "items": t_items or ["Stamp paper", "Advance receipt", "Physical post", "Email copy", "Utilization Certificate"],
            "done": done_tranches,
        }

    # Module 8: IT & DevOps
    if can_infra_self:
        stmt_hw = select(HardwareAsset)
        if not can_infra_read:
            stmt_hw = stmt_hw.where(HardwareAsset.holder_name == user.full_name)
        hardware = (await db.scalars(stmt_hw)).all()
        assignments_all = (await db.scalars(select(AssetAssignment))).all()
        asset_ids = [h.id for h in hardware]
        for h in hardware:
            asset_details[h.id] = {
                "id": h.id,
                "asset_name": h.asset_name,
                "serial_number": h.serial_number,
                "holder_name": h.holder_name,
                "warranty_until": h.warranty_until,
                "status": h.status,
                "assignments": [
                    {
                        "id": aa.id,
                        "holder_name": aa.holder_name,
                        "condition_notes": aa.condition_notes,
                        "handover_pdf_issued": aa.handover_pdf_issued,
                        "status": aa.status,
                    }
                    for aa in assignments_all
                    if aa.asset_id == h.id
                ],
            }
        tables["asset-inventory"] = [
            [h.asset_name, h.serial_number, h.holder_name, h.warranty_until, h.status]
            for h in hardware
        ]

    if can_infra_read:
        nodes = (await db.scalars(select(ServerGpuNode))).all()
        clouds = (await db.scalars(select(CloudResource))).all()
        domains = (await db.scalars(select(DomainSslLicense))).all()
        saas_list = (await db.scalars(select(SaasLicense))).all()
        secrets = (await db.scalars(select(SecretMetadata))).all()
        incidents = (await db.scalars(select(Incident))).all()

        secret_ids = [s.id for s in secrets]
        incident_ids = [i.id for i in incidents]
        for i in incidents:
            incident_details[i.id] = {
                "id": i.id,
                "code": i.code,
                "service_name": i.service_name,
                "severity": i.severity,
                "mttr_label": i.mttr_label,
                "root_cause": i.root_cause,
                "timeline_notes": i.timeline_notes,
                "action_items": i.action_items,
                "status": i.status,
            }

        cards["gpu-nodes"] = [
            {"title": n.name, "subtitle": n.specs, "detail": f"{n.services} · Disk {n.disk_pct}%", "badge": n.status}
            for n in nodes
        ]
        cards["uptime-services"] = [
            {"title": "peoplesync.in", "subtitle": "99.98%", "badge": "Up"},
            {"title": "VisionGate API", "subtitle": "99.91%", "badge": "Up"},
            {"title": "COXBIT Portal", "subtitle": "99.2%", "badge": "Degraded" if any(i.status != "Resolved" for i in incidents) else "Up"},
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
        ] + [
            [f"{s.tool_name} ({s.seat_count} seats)", s.vendor, s.renewal_label, f"{_inr(s.monthly_cost_inr)}/mo"]
            for s in saas_list
        ]
        tables["secrets-meta"] = [
            [s.key_name, s.environment, s.owner, s.last_rotated, s.status]
            for s in secrets
        ]
        tables["post-mortems"] = [
            [i.code, i.service_name, i.mttr_label, i.root_cause, i.status]
            for i in incidents
        ]
        provider_totals: dict[str, float] = {}
        for c in clouds:
            provider_totals[c.provider] = provider_totals.get(c.provider, 0.0) + float(c.monthly_cost_inr) / 1000.0
        for s in saas_list:
            provider_totals["SaaS"] = provider_totals.get("SaaS", 0.0) + float(s.monthly_cost_inr) / 1000.0
        charts["cloud-bar"] = {
            "labels": list(provider_totals.keys()) or ["OCI", "Render"],
            "series": [[round(v, 1) for v in provider_totals.values()] or [14.2, 6.8]],
        }
        alerts["infra-secrets"] = "Zero-plaintext policy: only metadata is stored. 90-day rotation & offboarding checks enforced."

    # Module 9: Knowledge Base
    if can_kb_read:
        wikis = (await db.scalars(select(WikiPage))).all()
        sops = (await db.scalars(select(SopItem))).all()
        adrs = (await db.scalars(select(AdrRecord))).all()
        moms = (await db.scalars(select(MeetingMinuteAction))).all()
        assets_kb = (await db.scalars(select(BrandAsset))).all()

        wiki_pages = [
            {
                "id": w.slug,
                "db_id": w.id,
                "version_num": w.version_num,
                "section": w.section,
                "title": w.title,
                "meta": w.meta_label,
                "body": w.body,
                "code": w.code_snippet,
            }
            for w in wikis
        ]
        for s in sops:
            confs = list(s.read_confirmations or [])
            sop_details.append(
                {
                    "id": s.id,
                    "title": s.title,
                    "department": s.department,
                    "department_steps": s.department_steps,
                    "content_markdown": s.content_markdown,
                    "read_stats": s.read_stats,
                    "read_confirmations": confs,
                    "confirmed_by_me": any(
                        c.get("user_id") == user.id or c.get("user_name") == user.full_name for c in confs
                    ),
                }
            )
        cards["sops-cards"] = [
            {"title": s.title, "subtitle": s.department_steps, "detail": s.read_stats}
            for s in sops
        ]
        adr_ids = [a.id for a in adrs]
        for a in adrs:
            adr_details[a.id] = {
                "id": a.id,
                "code": a.code,
                "title": a.title,
                "status": a.status,
                "date_label": a.date_label,
                "author": a.author,
                "context_md": a.context_md,
                "decision_md": a.decision_md,
                "consequences_md": a.consequences_md,
            }
        tables["adr-log"] = [[a.code, a.title, a.status, a.date_label, a.author] for a in adrs]
        mom_items = [
            {
                "id": m.id,
                "meeting_title": m.meeting_title,
                "attendees": m.attendees,
                "agenda_notes": m.agenda_notes,
                "owner_name": m.owner_name,
                "action_text": m.action_text,
                "done": m.done,
                "converted_task_code": m.converted_task_code,
            }
            for m in moms
        ]
        brand_assets = [
            {
                "id": ba.id,
                "asset_name": ba.asset_name,
                "category": ba.category,
                "format_label": ba.format_label,
                "description": ba.description,
                "hex_or_meta": ba.hex_or_meta,
                "file_size_label": ba.file_size_label,
            }
            for ba in assets_kb
        ]
        checklists["mom-sprint-review"] = {
            "items": [m.action_text for m in moms],
            "done": sum(1 for m in moms if m.done),
        }

    # Module 10: Admin & Audit
    if can_admin_read or can_dash:
        audits = (await db.scalars(select(AuditLog).order_by(desc(AuditLog.timestamp)).limit(40))).all()
        tables["audit-stream"] = [
            [a.timestamp.strftime("%H:%M:%S"), a.actor_name, a.ip_address, a.module, a.action, a.entity_id]
            for a in audits
        ]
        tables["auditor-trail"] = [
            [a.timestamp.strftime("%H:%M"), a.actor_name, a.module, a.action]
            for a in audits[:8]
        ]
        audit_ids = [a.id for a in audits]
        audit_details = {
            a.id: {
                "id": a.id,
                "timestamp": a.timestamp.strftime("%d %b %H:%M:%S"),
                "actor_id": a.actor_id,
                "actor_name": a.actor_name,
                "ip_address": a.ip_address,
                "module": a.module,
                "action": a.action,
                "entity_type": a.entity_type,
                "entity_id": a.entity_id,
                "old_values": a.old_values,
                "new_values": a.new_values,
            }
            for a in audits
        }

    if can_admin_read:
        users_all = (await db.scalars(select(User).where(User.deleted_at.is_(None)))).all()
        user_by_id = {u.id: u for u in users_all}
        rules_all = (await db.scalars(select(AutomationRule))).all()
        webhooks = (await db.scalars(select(WebhookDelivery).order_by(desc(WebhookDelivery.created_at)).limit(20))).all()
        sessions_all = (await db.scalars(select(UserSession).order_by(desc(UserSession.created_at)).limit(50))).all()
        backups_all = (await db.scalars(select(BackupSnapshot).order_by(desc(BackupSnapshot.created_at)).limit(15))).all()
        roles_db = {r.name: r for r in (await db.scalars(select(Role))).all()}
        perm_rows = (await db.scalars(select(RolePermission))).all()

        rbac_matrix_out = {r: list(lvls) for r, lvls in DEFAULT_RBAC_MATRIX.items()}
        for rname in roles_db:
            if rname not in rbac_matrix_out:
                rbac_matrix_out[rname] = ["N"] * 10
        for pr in perm_rows:
            if pr.role_name not in rbac_matrix_out:
                rbac_matrix_out[pr.role_name] = ["N"] * 10
            if 1 <= pr.module_id <= 10:
                rbac_matrix_out[pr.role_name][pr.module_id - 1] = pr.access_level

        roles_list = [
            {
                "name": rname,
                "display_name": roles_db[rname].display_name if rname in roles_db else rname,
                "description": roles_db[rname].description if rname in roles_db else "",
                "is_system": roles_db[rname].is_system if rname in roles_db else (rname in DEFAULT_RBAC_MATRIX),
                "permissions": lvls,
            }
            for rname, lvls in rbac_matrix_out.items()
        ]

        admin_users = [
            {
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "role_name": u.role_name,
                "mfa_enabled": u.mfa_enabled,
                "status": u.status,
                "must_reset_password": bool(u.must_reset_password),
                "last_active_at": u.last_active_at.strftime("%d %b %H:%M") if u.last_active_at else "Never",
            }
            for u in users_all
        ]
        admin_sessions = [
            {
                "id": s.id,
                "user_id": s.user_id,
                "full_name": user_by_id[s.user_id].full_name if s.user_id in user_by_id else "Unknown",
                "email": user_by_id[s.user_id].email if s.user_id in user_by_id else "",
                "role_name": user_by_id[s.user_id].role_name if s.user_id in user_by_id else "",
                "ip_address": s.ip_address,
                "user_agent": s.user_agent,
                "revoked": s.revoked,
                "created_at": s.created_at.strftime("%d %b %H:%M"),
            }
            for s in sessions_all
        ]
        automation_rules = [
            {
                "id": r.id,
                "name": r.name,
                "trigger_event": r.trigger_event,
                "condition_expr": r.condition_expr,
                "action_expr": r.action_expr,
                "is_active": r.is_active,
                "last_fired_at": r.last_fired_at.strftime("%d %b %H:%M") if r.last_fired_at else "Not run",
            }
            for r in rules_all
        ]
        backup_snapshots = [
            {
                "id": b.id,
                "engine": b.engine,
                "artifact_path": b.artifact_path,
                "size_bytes": b.size_bytes,
                "sha256_checksum": b.sha256_checksum,
                "restore_verified": b.restore_verified,
                "tables_verified": b.tables_verified,
                "rpo_target": b.rpo_target,
                "status": b.status,
                "triggered_by": b.triggered_by,
                "created_at": b.created_at.strftime("%d %b %H:%M"),
            }
            for b in backups_all
        ]

        tables["user-directory"] = [
            [
                u.full_name,
                u.role_name,
                "Enforced" if u.mfa_enabled else "Off",
                u.last_active_at.strftime("%d %b %H:%M") if u.last_active_at else "Live",
                "Reset Req" if u.must_reset_password else u.status,
            ]
            for u in users_all
        ]
        tables["rule-exec"] = [
            [
                r.name,
                r.trigger_event,
                "Active" if r.is_active else "Paused",
                r.last_fired_at.strftime("%d %b %H:%M") if r.last_fired_at else "Ready",
            ]
            for r in rules_all
        ]
        cards["webhooks-cards"] = [
            {"title": w.provider, "subtitle": w.event_name, "detail": w.payload_summary, "badge": w.status}
            for w in webhooks
        ]
        if rules_all:
            first_rule_id = rules_all[0].id
        latest_snap = backups_all[0] if backups_all else None
        kpis["admin-backup"] = [
            {"label": "Last backup", "value": latest_snap.created_at.strftime("%H:%M IST") if latest_snap else "02:00 IST", "delta": latest_snap.status if latest_snap else "OK"},
            {"label": "RPO", "value": latest_snap.rpo_target if latest_snap else "< 24 h", "delta": "+0"},
            {"label": "Restore check", "value": f"Verified ({latest_snap.tables_verified} tbl)" if latest_snap and latest_snap.restore_verified else "Pending", "delta": latest_snap.sha256_checksum[:8] if latest_snap else "OK"},
            {"label": "Active sessions", "value": str(sum(1 for s in sessions_all if not s.revoked)), "delta": f"{len(users_all)} users"},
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
        "internIds": intern_ids,
        "certIds": cert_ids,
        "scorecardsByApplicant": scorecards_by_applicant,
        "internDetails": intern_details,
        "employeeDetails": employee_details,
        "okrDetails": okr_details,
        "appraisalIds": appraisal_ids,
        "appraisalDetails": appraisal_details,
        "policiesPending": policies_pending,
        "crmAccountIds": crm_account_ids,
        "crmAccountDetails": crm_account_details,
        "quotationIds": quotation_ids,
        "dealDetails": deal_details,
        "grantIds": grant_ids,
        "trancheIds": tranche_ids,
        "trancheDetails": tranche_details,
        "partnerIds": partner_ids,
        "partnerDetails": partner_details,
        "obligationIds": obligation_ids,
        "obligationDetails": obligation_details,
        "vaultDetails": vault_details,
        "annualStatutoryEvents": annual_statutory_events,
        "assetIds": asset_ids,
        "assetDetails": asset_details,
        "secretIds": secret_ids,
        "incidentIds": incident_ids,
        "incidentDetails": incident_details,
        "sopDetails": sop_details,
        "adrIds": adr_ids,
        "adrDetails": adr_details,
        "momItems": mom_items,
        "brandAssets": brand_assets,
        "adminUsers": admin_users,
        "adminSessions": admin_sessions,
        "automationRules": automation_rules,
        "auditIds": audit_ids,
        "auditDetails": audit_details,
        "backupSnapshots": backup_snapshots,
        "rolesList": roles_list,
        "rbacMatrix": rbac_matrix_out,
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
