"""Module 1 Domain Service: Live SQL aggregations, utilization heatmaps, approvals, escalations & digests."""

from __future__ import annotations

import asyncio
import smtplib
from datetime import UTC, date, datetime, timedelta, timezone
from email.message import EmailMessage
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from fastapi import Request
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.ws import event_hub
from app.domains.compliance.models import ComplianceObligation, Grant
from app.domains.crm.models import Quotation
from app.domains.dashboard.schemas import DateRangeFilter, EscalationCreateIn
from app.domains.finance.models import Account, Expense, GrantLedger, Invoice, PayrollRun
from app.domains.finance.service import approve_or_reject_expense
from app.domains.hrms.models import EmployeeProfile, LeaveRequest
from app.domains.iam_audit.models import AuditLog, NotificationItem, User, WebhookDelivery
from app.domains.internships.models import Intern
from app.domains.projects.models import Milestone, Project, Task, TimeLog

try:
    IST: Any = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30))


def format_inr(val: Decimal | float | int) -> str:
    """Format numeric INR value with thousands grouping."""
    n = round(float(val))
    return f"₹{n:,}"


def format_lakhs(val: Decimal | float | int) -> str:
    """Format numeric INR value in Lakhs."""
    return f"₹{float(val) / 100000:.1f}L"


def pct_delta(current: float | Decimal, previous: float | Decimal) -> str:
    """Compute formatted signed percentage delta against a baseline."""
    curr = float(current)
    prev = float(previous)
    if prev <= 0:
        if curr <= 0:
            return "0%"
        return "+100%"
    diff = ((curr - prev) / prev) * 100.0
    sign = "+" if diff >= 0 else ""
    return f"{sign}{diff:.1f}%"


def _as_utc_naive(dt: datetime | None, fallback: datetime) -> datetime:
    if dt is None:
        return fallback
    if dt.tzinfo is not None:
        return dt.astimezone(UTC).replace(tzinfo=None)
    return dt


def parse_short_date(label: str, fallback: date, ref_date: date) -> date:
    """Parse short display dates like 'Dec 20', 'Jan 31', or ISO dates relative to ref_date."""
    cleaned = (label or "").strip()
    if not cleaned or cleaned in ("—", "TBD"):
        return fallback
    for fmt in ("%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            pass
    for fmt in ("%Y %b %d", "%Y %d %b"):
        try:
            parsed = datetime.strptime(f"{ref_date.year} {cleaned}", fmt).date()
            year = ref_date.year
            if parsed.month < ref_date.month - 6:
                year += 1
            elif parsed.month > ref_date.month + 6:
                year -= 1
            return parsed.replace(year=year)
        except ValueError:
            pass
    return fallback


def resolve_date_bounds(
    range_filter: DateRangeFilter, now_dt: datetime | None = None
) -> tuple[datetime, datetime, datetime, datetime]:
    """Return (curr_start, curr_end, prev_start, prev_end) as UTC-naive datetimes."""
    now = _as_utc_naive(now_dt or datetime.now(UTC), datetime.now(UTC).replace(tzinfo=None))
    end = now

    if range_filter == "MTD":
        curr_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        prev_end = curr_start - timedelta(microseconds=1)
        prev_start = prev_end.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    elif range_filter == "QTD":
        q_month = ((now.month - 1) // 3) * 3 + 1
        curr_start = now.replace(month=q_month, day=1, hour=0, minute=0, second=0, microsecond=0)
        prev_end = curr_start - timedelta(microseconds=1)
        prev_q_month = ((prev_end.month - 1) // 3) * 3 + 1
        prev_start = prev_end.replace(month=prev_q_month, day=1, hour=0, minute=0, second=0, microsecond=0)
    else:  # YTD
        curr_start = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        prev_end = curr_start - timedelta(microseconds=1)
        prev_start = prev_end.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)

    return curr_start, end, prev_start, prev_end


def compute_financial_metrics(
    *,
    accounts: list[Account],
    invoices: list[Invoice],
    expenses: list[Expense],
    payroll_runs: list[PayrollRun],
    grants: list[Grant],
    grant_ledgers: list[GrantLedger],
    range_filter: DateRangeFilter,
    now_dt: datetime | None = None,
) -> dict[str, Any]:
    """Compute real SQL-backed Financial Health charts, runway, aging, and deltas."""
    now = _as_utc_naive(now_dt or datetime.now(UTC), datetime.now(UTC).replace(tzinfo=None))
    ref_date = now.date()
    curr_start, curr_end, prev_start, prev_end = resolve_date_bounds(range_filter, now)

    operating_bal = sum(
        (a.balance for a in accounts if a.account_type in ("BANK", "CASH")),
        Decimal("0.00"),
    )
    escrow_bal = sum(
        (a.balance for a in accounts if a.account_type == "ESCROW"),
        Decimal("0.00"),
    )
    # Matching reserve = 10% matching obligation on active grants (fallback to remaining ledger gap)
    matching_bal = sum(
        (g.sanctioned_amount * Decimal("0.10") for g in grants if g.status == "Active"),
        Decimal("0.00"),
    )
    if matching_bal <= 0 and grant_ledgers:
        matching_bal = sum(
            (g.allocated_amount * Decimal("0.10") for g in grant_ledgers),
            Decimal("0.00"),
        )

    total_split = operating_bal + escrow_bal + matching_bal
    if total_split > 0:
        op_pct = round(float(operating_bal / total_split) * 100)
        esc_pct = round(float(escrow_bal / total_split) * 100)
        match_pct = max(0, 100 - op_pct - esc_pct)
    else:
        op_pct, esc_pct, match_pct = 0, 0, 0

    cash_split_donut = [
        {"label": "Operating", "value": op_pct},
        {"label": "Grant escrow", "value": esc_pct},
        {"label": "Matching", "value": match_pct},
    ]

    # Runway calculation from operating balance & active monthly burn (approved/pending expenses + payroll runs)
    total_payroll = sum((p.total_payout for p in payroll_runs), Decimal("0.00"))
    avg_payroll = total_payroll / Decimal(str(max(1, len(payroll_runs))))
    active_expenses = sum(
        (e.amount for e in expenses if e.status != "Rejected"),
        Decimal("0.00"),
    )
    monthly_burn = avg_payroll + active_expenses
    if monthly_burn > 0:
        runway_months = round(min(24.0, max(0.5, float(operating_bal / monthly_burn))), 1)
    else:
        runway_months = 24.0 if operating_bal > 0 else 0.0

    runway_gauge = {
        "value": runway_months,
        "max": 12,
        "unit": f"months · burn {format_lakhs(monthly_burn)}/mo",
    }

    # Period-filtered invoices and burn series
    curr_invoices = [
        i for i in invoices if curr_start <= _as_utc_naive(i.created_at, now) <= curr_end
    ]
    prev_invoices = [
        i for i in invoices if prev_start <= _as_utc_naive(i.created_at, now) <= prev_end
    ]
    curr_billed = sum((i.subtotal for i in curr_invoices), Decimal("0.00"))
    prev_billed = sum((i.subtotal for i in prev_invoices), Decimal("0.00"))

    # Revenue vs Burn series adapted to MTD / QTD / YTD
    if range_filter == "MTD":
        labels = ["Wk 1", "Wk 2", "Wk 3", "Wk 4"]
        rev_buckets = [0.0, 0.0, 0.0, 0.0]
        burn_buckets = [0.0, 0.0, 0.0, 0.0]
        for inv in curr_invoices:
            dt = _as_utc_naive(inv.created_at, now)
            idx = min(3, (dt.day - 1) // 7)
            rev_buckets[idx] += float(inv.subtotal) / 100000.0
        # Spread monthly payroll + expenses across weeks up to current week
        curr_wk = min(3, (now.day - 1) // 7)
        weekly_burn = float(monthly_burn) / 100000.0 / 4.0
        for idx in range(curr_wk + 1):
            burn_buckets[idx] = round(weekly_burn, 2)
        rev_series = [round(v, 2) for v in rev_buckets]
        burn_series = burn_buckets
    elif range_filter == "QTD":
        q_start_month = ((now.month - 1) // 3) * 3 + 1
        q_months = [q_start_month, q_start_month + 1, q_start_month + 2]
        labels = [date(now.year, m, 1).strftime("%b") for m in q_months]
        rev_buckets = [0.0, 0.0, 0.0]
        burn_buckets = [0.0, 0.0, 0.0]
        for inv in curr_invoices:
            dt = _as_utc_naive(inv.created_at, now)
            if dt.month in q_months:
                rev_buckets[q_months.index(dt.month)] += float(inv.subtotal) / 100000.0
        for idx, m in enumerate(q_months):
            if m <= now.month:
                burn_buckets[idx] = round(float(monthly_burn) / 100000.0, 2)
        rev_series = [round(v, 2) for v in rev_buckets]
        burn_series = burn_buckets
    else:  # YTD: trailing 6 months within current year ending at current month
        month_indices = list(range(max(1, now.month - 5), now.month + 1))
        labels = [date(now.year, m, 1).strftime("%b") for m in month_indices]
        rev_buckets = [0.0 for _ in month_indices]
        burn_buckets = [round(float(monthly_burn) / 100000.0, 2) for _ in month_indices]
        for inv in curr_invoices:
            dt = _as_utc_naive(inv.created_at, now)
            if dt.month in month_indices:
                rev_buckets[month_indices.index(dt.month)] += float(inv.subtotal) / 100000.0
        rev_series = [round(v, 2) for v in rev_buckets]
        burn_series = burn_buckets

    rev_burn_area = {"labels": labels, "series": [rev_series, burn_series]}

    # Live AR Aging buckets (0-30, 31-60, 60+)
    b_0_30 = Decimal("0.00")
    b_31_60 = Decimal("0.00")
    b_60_plus = Decimal("0.00")
    for inv in invoices:
        if inv.status in ("Paid",):
            continue
        due_dt = parse_short_date(inv.due_date, _as_utc_naive(inv.created_at, now).date(), ref_date)
        age_days = max(0, (ref_date - due_dt).days)
        if inv.status == "Overdue" and age_days == 0:
            age_days = 31
        if age_days <= 30:
            b_0_30 += inv.net_receivable
        elif age_days <= 60:
            b_31_60 += inv.net_receivable
        else:
            b_60_plus += inv.net_receivable

    aging_bar = {
        "labels": ["0–30", "31–60", "60+"],
        "series": [
            [
                round(float(b_0_30) / 100000.0, 1),
                round(float(b_31_60) / 100000.0, 1),
                round(float(b_60_plus) / 100000.0, 1),
            ]
        ],
    }

    liquid_total = operating_bal + escrow_bal
    recv_total = sum((i.total_amount for i in invoices if i.status in ("Sent", "Overdue")), Decimal("0.00"))
    unpaid_curr = sum((i.total_amount for i in curr_invoices if i.status in ("Sent", "Overdue")), Decimal("0.00"))
    unpaid_prev = sum((i.total_amount for i in prev_invoices if i.status in ("Sent", "Overdue")), Decimal("0.00"))

    return {
        "liquid_total": liquid_total,
        "operating_bal": operating_bal,
        "escrow_bal": escrow_bal,
        "recv_total": recv_total,
        "curr_billed": curr_billed,
        "prev_billed": prev_billed,
        "billed_delta": pct_delta(curr_billed, prev_billed),
        "recv_delta": pct_delta(unpaid_curr, unpaid_prev),
        "cash_delta": pct_delta(liquid_total, max(Decimal("1"), liquid_total - curr_billed + monthly_burn)),
        "monthly_burn": monthly_burn,
        "runway_months": runway_months,
        "runway_gauge": runway_gauge,
        "cash_split_donut": cash_split_donut,
        "rev_burn_area": rev_burn_area,
        "aging_bar": aging_bar,
    }


def compute_utilization_heatmap(
    timelogs: list[TimeLog],
    employees: list[EmployeeProfile],
    now_dt: datetime | None = None,
) -> dict[str, Any]:
    """Build real 14-day daily utilization % matrix from projects.time_logs."""
    now = _as_utc_naive(now_dt or datetime.now(UTC), datetime.now(UTC).replace(tzinfo=None))
    end_day = now.date()
    days = [end_day - timedelta(days=offset) for offset in range(13, -1, -1)]
    day_labels = [d.strftime("%d %b") for d in days]

    seen_names: list[str] = []
    for tl in timelogs:
        if tl.user_name and tl.user_name not in seen_names:
            seen_names.append(tl.user_name)
    for emp in employees:
        if emp.full_name and emp.full_name not in seen_names:
            seen_names.append(emp.full_name)
    row_names = seen_names[:8]

    hours_by_user_day: dict[tuple[str, date], float] = {}
    for tl in timelogs:
        tl_day = _as_utc_naive(tl.logged_at, now).date()
        key = (tl.user_name, tl_day)
        hours_by_user_day[key] = hours_by_user_day.get(key, 0.0) + float(tl.hours)

    values: list[list[int]] = []
    for name in row_names:
        row_vals: list[int] = []
        for d in days:
            hrs = hours_by_user_day.get((name, d), 0.0)
            row_vals.append(min(100, round((hrs / 8.0) * 100)))
        values.append(row_vals)

    return {"rows": row_names, "days": day_labels, "values": values}


def classify_statutory_window(
    obligations: list[ComplianceObligation], now_dt: datetime | None = None
) -> list[dict[str, Any]]:
    """Compute live countdown days and T-14/T-7/T-1 alert windows for compliance obligations."""
    now = _as_utc_naive(now_dt or datetime.now(UTC), datetime.now(UTC).replace(tzinfo=None))
    ref_date = now.date()
    results: list[dict[str, Any]] = []
    for ob in obligations:
        if ob.status in ("Filed", "Paid"):
            results.append(
                {
                    "obligation": ob,
                    "days_left": None,
                    "window_label": ob.window_label,
                    "alert_tier": None,
                }
            )
            continue
        due_dt = parse_short_date(ob.due_label, ref_date + timedelta(days=30), ref_date)
        days_left = (due_dt - ref_date).days
        if days_left <= 1:
            tier = "T-1"
            win_lbl = f"{max(0, days_left)} day (T-1)"
        elif days_left <= 7:
            tier = "T-7"
            win_lbl = f"{days_left} days (T-7)"
        elif days_left <= 14:
            tier = "T-14"
            win_lbl = f"{days_left} days (T-14)"
        elif days_left <= 30:
            tier = "30d"
            win_lbl = f"{days_left} days (≤30d)"
        elif days_left <= 60:
            tier = "60d"
            win_lbl = f"{days_left} days (≤60d)"
        else:
            tier = "90d"
            win_lbl = f"{days_left} days"
        results.append(
            {
                "obligation": ob,
                "days_left": days_left,
                "window_label": win_lbl,
                "alert_tier": tier if days_left <= 14 else None,
            }
        )
    return results


async def build_unified_approvals_data(db: AsyncSession) -> dict[str, Any]:
    """Return pending Expense, LeaveRequest, Quotation, and PayrollRun approvals with audit history & comments."""
    expenses = (await db.scalars(select(Expense).where(Expense.status == "Pending"))).all()
    leaves = (await db.scalars(select(LeaveRequest).where(LeaveRequest.status == "Pending"))).all()
    quotations = (
        await db.scalars(select(Quotation).where(Quotation.status.in_(("Review", "Pending"))))
    ).all()
    payrolls = (
        await db.scalars(select(PayrollRun).where(PayrollRun.status.in_(("Draft", "Pending"))))
    ).all()

    items: list[dict[str, Any]] = []
    for e in expenses:
        kind = "Vendor bill" if e.expense_type == "VENDOR_BILL" else "Expense claim"
        items.append(
            {
                "id": e.id,
                "reference": e.reference,
                "kind": kind,
                "from": e.submitted_by,
                "amount": format_inr(e.amount),
                "status": e.status,
                "entity_type": "Expense",
            }
        )
    for l in leaves:
        items.append(
            {
                "id": l.id,
                "reference": l.reference,
                "kind": "Leave request",
                "from": l.employee_name,
                "amount": f"{l.days} days",
                "status": l.status,
                "entity_type": "LeaveRequest",
            }
        )
    for q in quotations:
        items.append(
            {
                "id": q.id,
                "reference": q.quote_code,
                "kind": "Quotation sign-off",
                "from": q.client_name,
                "amount": format_inr(q.value_excl_gst),
                "status": q.status,
                "entity_type": "Quotation",
            }
        )
    for pr in payrolls:
        items.append(
            {
                "id": pr.id,
                "reference": f"PAY-{pr.period_label}",
                "kind": "Payroll & stipends",
                "from": "Finance Desk",
                "amount": format_inr(pr.total_payout),
                "status": pr.status,
                "entity_type": "PayrollRun",
            }
        )

    refs = [it["reference"] for it in items] + [it["id"] for it in items]
    audit_map: dict[str, list[dict[str, Any]]] = {}
    comment_map: dict[str, list[dict[str, str]]] = {}
    if refs:
        logs = (
            await db.scalars(
                select(AuditLog)
                .where(AuditLog.entity_id.in_(refs))
                .order_by(desc(AuditLog.timestamp))
                .limit(100)
            )
        ).all()
        for lg in logs:
            if lg.action == "approval.comment" and lg.new_values:
                comment_map.setdefault(lg.entity_id, []).append(
                    {
                        "actor": lg.actor_name,
                        "comment": str(lg.new_values.get("comment", "")),
                        "time": lg.timestamp.strftime("%d %b %H:%M"),
                    }
                )
            else:
                audit_map.setdefault(lg.entity_id, []).append(
                    {
                        "action": lg.action,
                        "actor": lg.actor_name,
                        "old": lg.old_values,
                        "new": lg.new_values,
                        "time": lg.timestamp.strftime("%d %b %H:%M"),
                    }
                )

    for it in items:
        ref = it["reference"]
        uid = it["id"]
        it["comments"] = comment_map.get(uid, []) + comment_map.get(ref, [])
        it["audit_trail"] = audit_map.get(ref, []) + audit_map.get(uid, [])

    return {"items": items}


async def apply_approval_decision(
    db: AsyncSession,
    *,
    item_id: str,
    decision: str,
    actor: User,
    request: Request | None = None,
) -> dict[str, str] | None:
    """Apply Approved/Rejected decision across Expense, LeaveRequest, Quotation, or PayrollRun."""
    exp = await db.scalar(select(Expense).where(Expense.id == item_id))
    if exp:
        updated = await approve_or_reject_expense(
            db, exp=exp, decision=decision, actor=actor, request=request
        )
        await event_hub.broadcast("approval.decided", {"reference": updated.reference, "status": updated.status})
        return {"id": updated.id, "reference": updated.reference, "status": updated.status}

    lv = await db.scalar(select(LeaveRequest).where(LeaveRequest.id == item_id))
    if lv:
        old = lv.status
        lv.status = decision
        await record_audit(
            db,
            actor=actor,
            module="HRMS",
            action=f"{decision} leave",
            entity_type="LeaveRequest",
            entity_id=lv.reference,
            old_values={"status": old},
            new_values={"status": decision},
            request=request,
        )
        await db.commit()
        await event_hub.broadcast("approval.decided", {"reference": lv.reference, "status": lv.status})
        return {"id": lv.id, "reference": lv.reference, "status": lv.status}

    qt = await db.scalar(select(Quotation).where(Quotation.id == item_id))
    if qt:
        old = qt.status
        qt.status = decision
        await record_audit(
            db,
            actor=actor,
            module="CRM",
            action=f"{decision} quotation",
            entity_type="Quotation",
            entity_id=qt.quote_code,
            old_values={"status": old},
            new_values={"status": decision},
            request=request,
        )
        await db.commit()
        await event_hub.broadcast("approval.decided", {"reference": qt.quote_code, "status": qt.status})
        return {"id": qt.id, "reference": qt.quote_code, "status": qt.status}

    pr = await db.scalar(select(PayrollRun).where(PayrollRun.id == item_id))
    if pr:
        old = pr.status
        pr.status = decision
        ref = f"PAY-{pr.period_label}"
        await record_audit(
            db,
            actor=actor,
            module="Finance",
            action=f"{decision} payroll run",
            entity_type="PayrollRun",
            entity_id=ref,
            old_values={"status": old},
            new_values={"status": decision},
            request=request,
        )
        await db.commit()
        await event_hub.broadcast("approval.decided", {"reference": ref, "status": pr.status})
        return {"id": pr.id, "reference": ref, "status": pr.status}

    return None


async def resolve_approval_entity(db: AsyncSession, item_id: str) -> tuple[str, str] | None:
    """Resolve (entity_type, reference) for an approval item ID across supported tables."""
    exp = await db.scalar(select(Expense).where(Expense.id == item_id))
    if exp:
        return ("Expense", exp.reference)
    lv = await db.scalar(select(LeaveRequest).where(LeaveRequest.id == item_id))
    if lv:
        return ("LeaveRequest", lv.reference)
    qt = await db.scalar(select(Quotation).where(Quotation.id == item_id))
    if qt:
        return ("Quotation", qt.quote_code)
    pr = await db.scalar(select(PayrollRun).where(PayrollRun.id == item_id))
    if pr:
        return ("PayrollRun", f"PAY-{pr.period_label}")
    return None


async def create_delivery_escalation(
    db: AsyncSession,
    *,
    body: EscalationCreateIn,
    actor: User,
    request: Request | None = None,
) -> dict[str, Any]:
    """Create a 1-click escalation from Delivery Pulse onto Project health, Sprint tasks, and alerts."""
    project = await db.scalar(select(Project).where(Project.name == body.project_name))
    old_health = project.health if project else "Green"
    if project:
        project.health = body.severity

    # Create or flag a sprint follow-up task in Backlog/Ready so delivery teams see the escalation immediately.
    existing_count = len((await db.scalars(select(Task))).all())
    esc_code = f"ESC-{existing_count + 101}"
    esc_task = Task(
        code=esc_code,
        title=f"[Escalation] {body.entity_title}: {body.note[:120]}",
        project_id=project.id if project else None,
        stage="Ready",
        story_points=2,
        priority="Critical" if body.severity == "Red" else "High",
        assignee_name=project.lead_name if project else "Tech Lead",
    )
    db.add(esc_task)

    notif = NotificationItem(
        title=f"{body.severity} Escalation ({body.project_name}): {body.entity_title} — {body.note[:90]}",
        category="Escalation",
        module_id=3,
        tab_index=0,
        is_read=False,
    )
    db.add(notif)

    await record_audit(
        db,
        actor=actor,
        module="Dashboard",
        action="delivery.escalation",
        entity_type=body.entity_type.capitalize(),
        entity_id=body.entity_title,
        old_values={"health": old_health},
        new_values={
            "severity": body.severity,
            "project": body.project_name,
            "task_code": esc_code,
            "note": body.note,
        },
        request=request,
    )
    await db.commit()
    await db.refresh(notif)

    await event_hub.broadcast(
        "escalation.created",
        {
            "project": body.project_name,
            "entity_title": body.entity_title,
            "severity": body.severity,
            "task_code": esc_code,
        },
    )
    return {
        "status": "escalated",
        "task_code": esc_code,
        "notification_id": notif.id,
        "project_health": body.severity,
    }


async def execute_statutory_deadline_check(
    db: AsyncSession, now_dt: datetime | None = None
) -> dict[str, Any]:
    """Scan T-14, T-7, and T-1 statutory compliance windows and enqueue deduplicated alerts."""
    now = _as_utc_naive(now_dt or datetime.now(UTC), datetime.now(UTC).replace(tzinfo=None))
    obligations = (await db.scalars(select(ComplianceObligation))).all()
    radar = classify_statutory_window(obligations, now)

    existing_titles = {
        n.title
        for n in (
            await db.scalars(
                select(NotificationItem).where(NotificationItem.category == "Compliance")
            )
        ).all()
    }

    queued: list[str] = []
    for entry in radar:
        tier = entry["alert_tier"]
        if not tier:
            continue
        ob: ComplianceObligation = entry["obligation"]
        title = f"[{tier}] {ob.form_name} ({ob.period}) due {ob.due_label} · Owner: {ob.owner}"
        if title not in existing_titles:
            db.add(
                NotificationItem(
                    title=title,
                    category="Compliance",
                    module_id=1,
                    tab_index=3,
                    is_read=False,
                )
            )
            queued.append(title)

    await db.commit()
    if queued:
        await event_hub.broadcast("compliance.alerts_queued", {"count": len(queued)})

    return {
        "status": "checked",
        "alerts_queued": len(queued),
        "alerts": queued,
        "checked_at": datetime.now(UTC).isoformat(),
    }


async def execute_daily_executive_digest(
    db: AsyncSession, range_filter: DateRangeFilter = "MTD"
) -> dict[str, Any]:
    """Compile the 9:00 AM IST Executive Digest from live DB state and dispatch/log delivery."""
    settings = get_settings()
    accounts = (await db.scalars(select(Account))).all()
    invoices = (await db.scalars(select(Invoice))).all()
    expenses = (await db.scalars(select(Expense))).all()
    payroll_runs = (await db.scalars(select(PayrollRun))).all()
    grants = (await db.scalars(select(Grant))).all()
    grant_ledgers = (await db.scalars(select(GrantLedger))).all()
    projects = (await db.scalars(select(Project))).all()
    obligations = (await db.scalars(select(ComplianceObligation))).all()

    fin = compute_financial_metrics(
        accounts=accounts,
        invoices=invoices,
        expenses=expenses,
        payroll_runs=payroll_runs,
        grants=grants,
        grant_ledgers=grant_ledgers,
        range_filter=range_filter,
    )
    approvals = await build_unified_approvals_data(db)
    at_risk_projects = [p.name for p in projects if p.health in ("Red", "Amber")]
    overdue_invoices = [i for i in invoices if i.status == "Overdue"]
    imminent_compliance = [
        f"{r['obligation'].form_name} ({r['alert_tier']})"
        for r in classify_statutory_window(obligations)
        if r["alert_tier"]
    ]

    ist_now = datetime.now(IST)
    summary_text = (
        f"PeopleSync Daily Executive Digest ({ist_now.strftime('%d %b %Y %H:%M IST')}): "
        f"Cash {format_lakhs(fin['liquid_total'])}, Runway {fin['runway_months']} mo, "
        f"Overdue AR {len(overdue_invoices)} ({format_lakhs(sum((i.total_amount for i in overdue_invoices), Decimal('0')))}), "
        f"At-Risk Projects {len(at_risk_projects)}, Pending Approvals {len(approvals['items'])}, "
        f"Imminent Filings {len(imminent_compliance)}."
    )

    delivery_status = "Simulated"
    channels_used: list[str] = []

    if settings.smtp_host:
        try:
            msg = EmailMessage()
            msg["Subject"] = f"PeopleSync 09:00 IST Digest · {ist_now.strftime('%d %b %Y')}"
            msg["From"] = settings.smtp_user or "peoplesync@nuvam.in"
            msg["To"] = ", ".join(settings.digest_recipients)
            msg.set_content(summary_text)
            await asyncio.to_thread(
                _send_smtp_sync,
                settings.smtp_host,
                settings.smtp_port,
                settings.smtp_user,
                settings.smtp_password,
                msg,
            )
            delivery_status = "Delivered"
            channels_used.append("SMTP")
        except Exception:
            delivery_status = "Failed"

    if settings.whatsapp_webhook_url:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    settings.whatsapp_webhook_url,
                    json={"event": "daily_executive_digest", "summary": summary_text},
                )
                if resp.status_code < 400:
                    delivery_status = "Delivered"
                    channels_used.append("WhatsApp")
        except Exception:
            if delivery_status != "Delivered":
                delivery_status = "Failed"

    if not channels_used:
        channels_used.append("DryRun")

    log = WebhookDelivery(
        provider="executive-digest",
        event_name="daily_digest_0900_ist",
        status=delivery_status,
        payload_summary=summary_text[:500],
    )
    db.add(log)
    await db.commit()

    return {
        "status": delivery_status.lower(),
        "channels": channels_used,
        "summary": summary_text,
        "snapshot": {
            "cash_inr": str(fin["liquid_total"]),
            "runway_months": fin["runway_months"],
            "overdue_count": len(overdue_invoices),
            "at_risk_projects": at_risk_projects,
            "pending_approvals": len(approvals["items"]),
            "imminent_compliance": imminent_compliance,
        },
        "dispatched_at": datetime.now(UTC).isoformat(),
    }


def _send_smtp_sync(
    host: str, port: int, user: str, password: str, msg: EmailMessage
) -> None:
    with smtplib.SMTP(host, port, timeout=5) as server:
        server.starttls()
        if user and password:
            server.login(user, password)
        server.send_message(msg)
