"""Module 5 Service: KYC vault encryption/masking, leave overlap, 28th attendance lock, OKRs, appraisals & exit letters."""

from __future__ import annotations

import hashlib
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4

from fastapi import HTTPException, Request
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.security import encrypt_kyc_value, mask_aadhaar, mask_pan
from app.core.ws import event_hub
from app.domains.finance.models import PayrollRun, Payslip
from app.domains.hrms.models import (
    AppraisalReview,
    AttendanceLock,
    AttendanceLog,
    EmployeeProfile,
    Holiday,
    LeaveRequest,
    LeaveType,
    OKR,
    PolicyAcknowledgment,
    UserPolicyAcceptance,
)
from app.domains.iam_audit.models import NotificationItem, User
from app.domains.internships.models import Intern
from app.domains.internships.service import build_simple_pdf


def serialize_employee_360(emp: EmployeeProfile) -> dict[str, Any]:
    """Return safe Employee 360 payload exposing only masked PAN/Aadhaar/Bank metadata."""
    return {
        "id": emp.id,
        "user_id": emp.user_id,
        "full_name": emp.full_name,
        "email": emp.email,
        "title": emp.title,
        "department": emp.department,
        "reports_to": emp.reports_to,
        "location": emp.location,
        "phone": emp.phone,
        "emergency_contact": emp.emergency_contact,
        "bank_account_masked": emp.bank_account_masked,
        "ifsc_code": emp.ifsc_code,
        "pan_masked": emp.pan_masked,
        "aadhaar_masked": emp.aadhaar_masked,
        "has_kyc_vault": bool(emp.pan_encrypted or emp.aadhaar_encrypted),
        "compensation_history": emp.compensation_history or [],
        "joined_date": emp.joined_date,
        "status": emp.status,
    }


async def update_employee_kyc(
    db: AsyncSession,
    *,
    emp_id: str,
    body: Any,
    actor: User,
    request: Request | None = None,
) -> dict[str, Any]:
    """Encrypt & store sensitive KYC values at rest while updating masked display fields."""
    emp = await db.scalar(select(EmployeeProfile).where(EmployeeProfile.id == emp_id))
    if not emp:
        raise HTTPException(status_code=404, detail="Employee profile not found")

    if body.department is not None:
        emp.department = body.department
    if body.phone is not None:
        emp.phone = body.phone
    if body.emergency_contact is not None:
        emp.emergency_contact = body.emergency_contact
    if body.ifsc_code is not None:
        emp.ifsc_code = body.ifsc_code.upper()
    if body.bank_account_number:
        digits = "".join(ch for ch in body.bank_account_number if ch.isalnum())
        emp.bank_account_masked = f"{'X' * max(4, len(digits) - 4)}{digits[-4:]}"
    if body.pan_number:
        emp.pan_encrypted = encrypt_kyc_value(body.pan_number.upper())
        emp.pan_masked = mask_pan(body.pan_number)
    if body.aadhaar_number:
        emp.aadhaar_encrypted = encrypt_kyc_value(body.aadhaar_number)
        emp.aadhaar_masked = mask_aadhaar(body.aadhaar_number)

    await record_audit(
        db,
        actor=actor,
        module="HRMS",
        action="Update employee KYC/Bank",
        entity_type="EmployeeProfile",
        entity_id=emp.full_name,
        new_values={"pan_masked": emp.pan_masked, "aadhaar_masked": emp.aadhaar_masked, "ifsc": emp.ifsc_code},
        request=request,
    )
    await db.commit()
    return serialize_employee_360(emp)


async def apply_leave_with_overlap_check(
    db: AsyncSession,
    *,
    body: Any,
    user: User,
    request: Request | None = None,
) -> dict[str, Any]:
    """Create a LeaveRequest and warn managers when concurrent team absence exceeds 30%."""
    employees = (await db.scalars(select(EmployeeProfile))).all()
    team_members = [e for e in employees if e.department == body.project_team] or employees
    team_size = max(1, len(team_members))

    existing_leaves = (
        await db.scalars(
            select(LeaveRequest).where(
                LeaveRequest.project_team == body.project_team,
                LeaveRequest.status != "Rejected",
            )
        )
    ).all()

    req_tokens = {tok.lower() for tok in body.date_label.replace("–", " ").replace("-", " ").split() if len(tok) >= 2}
    overlapping = [
        lv
        for lv in existing_leaves
        if lv.date_label == body.date_label
        or any(tok in lv.date_label.lower() for tok in req_tokens if tok.isdigit())
    ]
    overlap_ratio = (len(overlapping) + 1) / float(team_size)
    has_warning = overlap_ratio > 0.30

    req = LeaveRequest(
        reference=f"LV-{uuid4().hex[:6].upper()}",
        employee_name=user.full_name,
        leave_type=body.leave_type,
        days=body.days,
        date_label=body.date_label,
        project_team=body.project_team,
        overlap_warning=has_warning,
        status="Pending",
    )
    db.add(req)

    warning_msg: str | None = None
    if has_warning:
        pct = round(overlap_ratio * 100)
        warning_msg = f"Team overlap warning: {pct}% of {body.project_team} is scheduled off on {body.date_label} (>30% threshold)."
        db.add(
            NotificationItem(
                title=warning_msg,
                category="HRMS",
                module_id=5,
                tab_index=2,
                is_read=False,
            )
        )

    await record_audit(
        db,
        actor=user,
        module="HRMS",
        action="Apply leave",
        entity_type="LeaveRequest",
        entity_id=req.reference,
        new_values={"days": body.days, "type": body.leave_type, "overlap_warning": has_warning},
        request=request,
    )
    await db.commit()
    return {
        "leave": req,
        "overlap_warning": has_warning,
        "overlap_pct": round(overlap_ratio * 100),
        "warning_message": warning_msg,
    }


async def execute_monthly_attendance_lock(
    db: AsyncSession,
    *,
    period_label: str = "Dec 2026",
    actor_name: str = "Celery Beat (28th Lock)",
) -> dict[str, Any]:
    """Lock attendance for the payroll period and push computed LOP days into finance.payslips."""
    employees = (await db.scalars(select(EmployeeProfile))).all()
    approved_leaves = (await db.scalars(select(LeaveRequest).where(LeaveRequest.status == "Approved"))).all()

    leave_days_by_emp: dict[str, int] = {}
    for lv in approved_leaves:
        leave_days_by_emp[lv.employee_name] = leave_days_by_emp.get(lv.employee_name, 0) + lv.days

    lop_map: dict[str, int] = {}
    for emp in employees:
        # 1 paid leave allowance in cycle; excess approved leave counts toward LOP
        total_lv = leave_days_by_emp.get(emp.full_name, 0)
        lop_map[emp.full_name] = max(0, total_lv - 1)

    existing_lock = await db.scalar(select(AttendanceLock).where(AttendanceLock.period_label == period_label))
    if existing_lock:
        existing_lock.lop_summary_json = lop_map
        existing_lock.locked_by = actor_name
        existing_lock.locked_at = datetime.now(UTC)
        lock_rec = existing_lock
    else:
        lock_rec = AttendanceLock(
            period_label=period_label,
            locked_by=actor_name,
            lop_summary_json=lop_map,
            status="Locked",
        )
        db.add(lock_rec)

    # Propagate LOP days directly into any Draft payslips for the locked period
    runs = (await db.scalars(select(PayrollRun).where(PayrollRun.period_label == period_label))).all()
    updated_payslips = 0
    for run in runs:
        if run.status != "Draft":
            continue
        slips = (await db.scalars(select(Payslip).where(Payslip.payroll_run_id == run.id))).all()
        new_total = Decimal("0.00")
        for ps in slips:
            if ps.recipient_type == "Staff":
                lop = lop_map.get(ps.recipient_name, 0)
                ps.lop_days = lop
                ps.payable_days = max(0, 30 - lop)
                base_gross = Decimal("68000.00")
                gross = (base_gross * Decimal(ps.payable_days) / Decimal(30)).quantize(Decimal("0.01"))
                ps.gross_pay = gross
                ps.tds_deduction = (gross * Decimal("0.05")).quantize(Decimal("0.01"))
                ps.net_pay = max(Decimal("0.00"), gross - ps.pf_deduction - ps.pt_deduction - ps.tds_deduction)
                updated_payslips += 1
            new_total += ps.net_pay
        run.total_payout = new_total.quantize(Decimal("0.01"))

    db.add(
        NotificationItem(
            title=f"Attendance locked for {period_label} · {updated_payslips} finance payslips synced",
            category="HRMS",
            module_id=2,
            tab_index=3,
            is_read=False,
        )
    )
    await db.commit()
    await event_hub.broadcast("hrms.attendance_locked", {"period": period_label, "payslips_synced": updated_payslips})
    return {
        "status": "locked",
        "period_label": period_label,
        "lop_summary": lop_map,
        "updated_payslips": updated_payslips,
    }


def build_relieving_letter_pdf(person_name: str, emp: EmployeeProfile | None) -> bytes:
    """Render official PeopleSync Relieving & Experience Letter PDF."""
    title_role = emp.title if emp else "Software Engineer"
    dept = emp.department if emp else "Engineering"
    joined = emp.joined_date if emp else "Jan 2025"
    today_str = date.today().strftime("%d %b %Y")
    lines = [
        "Issuer: PeopleSync / Nuvam Infotech Private Limited (Coimbatore, Tamil Nadu)",
        f"Date: {today_str}",
        "",
        "TO WHOMSOEVER IT MAY CONCERN",
        "",
        f"This certifies that {person_name} served with Nuvam Infotech Private Limited",
        f"as {title_role} in the {dept} department from {joined} to {today_str}.",
        "",
        "EXIT CLEARANCE VERIFICATION:",
        "- Knowledge Transfer & Code Handover: Completed",
        "- IT Hardware Custody & Access Tokens: Cleared & Revoked",
        "- Final Settlement Status: Approved for Release",
        "",
        "During their tenure, their conduct and engineering contributions were exemplary.",
        "We wish them every success in their future endeavors.",
        "",
        "Authorized Signatory · PeopleSync HR & Operations",
    ]
    return build_simple_pdf(f"Relieving & Experience Letter · {person_name}", lines)


async def acknowledge_user_policy(
    db: AsyncSession,
    *,
    user: User,
    policy_name: str,
    typed_signature: str,
    request: Request | None = None,
) -> dict[str, Any]:
    """Record a user's digital e-signature for mandatory NDA/IP & HR policies."""
    sig_hash = hashlib.sha256(f"{user.id}:{policy_name}:{typed_signature}".encode("utf-8")).hexdigest()[:32]
    existing = await db.scalar(
        select(UserPolicyAcceptance).where(
            UserPolicyAcceptance.user_id == user.id,
            UserPolicyAcceptance.policy_name == policy_name,
        )
    )
    if existing:
        existing.signature_hash = sig_hash
        existing.accepted_at = datetime.now(UTC)
    else:
        db.add(
            UserPolicyAcceptance(
                user_id=user.id,
                policy_name=policy_name,
                signature_hash=sig_hash,
            )
        )

    pol_row = await db.scalar(
        select(PolicyAcknowledgment).where(PolicyAcknowledgment.policy_name == policy_name)
    )
    if pol_row:
        pol_row.ack_pct = 100
        pol_row.status = "Signed"

    await record_audit(
        db,
        actor=user,
        module="HRMS",
        action="Accept policy",
        entity_type="PolicyAcknowledgment",
        entity_id=policy_name,
        new_values={"signature": typed_signature, "hash": sig_hash},
        request=request,
    )
    await db.commit()
    return {"policy_name": policy_name, "accepted": True, "signature_hash": sig_hash}


def compute_hrms_workspace_blocks(
    *,
    employees: list[EmployeeProfile],
    attendance: list[AttendanceLog],
    leaves: list[LeaveRequest],
    leave_types: list[LeaveType],
    holidays: list[Holiday],
    okrs: list[OKR],
    appraisals: list[AppraisalReview],
    policies: list[PolicyAcknowledgment],
    accepted_policies: list[str],
    user_full_name: str,
) -> dict[str, Any]:
    """Compute live Module 5 workspace blocks, Employee 360 metadata, OKR sliders & Heatmap."""
    my_leaves = [lv for lv in leaves if lv.employee_name == user_full_name and lv.status != "Rejected"]
    hrms_leaves_kpis: list[dict[str, str]] = []
    for lt in leave_types[:4]:
        used = sum(lv.days for lv in my_leaves if lv.leave_type.lower() == lt.name.lower())
        rem = max(0, lt.annual_quota - used)
        hrms_leaves_kpis.append({"label": lt.name, "value": f"{rem} / {lt.annual_quota}", "delta": f"-{used}" if used else "0"})

    cal_events: list[dict[str, Any]] = []
    for h in holidays:
        if h.holiday_date.month == 12 or len(cal_events) < 3:
            cal_events.append({"day": min(31, max(1, h.holiday_date.day)), "label": h.name[:12], "tone": "ok"})
    for lv in leaves[:6]:
        digits = [int(tok) for tok in lv.date_label.replace("–", " ").replace("-", " ").split() if tok.isdigit()]
        day_num = min(31, max(1, digits[0])) if digits else 15
        cal_events.append({"day": day_num, "label": f"{lv.employee_name.split()[0]} {lv.leave_type[:2].upper()}", "tone": "bd" if lv.overlap_warning else "wn"})

    # 14-day Attendance Heatmap from AttendanceLog
    today = date.today()
    days = [today - timedelta(days=offset) for offset in range(13, -1, -1)]
    day_labels = [d.strftime("%d %b") for d in days]
    emp_names = [e.full_name for e in employees[:6]]
    att_set = {(a.employee_name, a.work_date) for a in attendance}
    att_values = [[100 if (name, d) in att_set else 0 for d in days] for name in emp_names]

    appraisal_rows = [
        [ap.employee_name, str(ap.self_rating), str(ap.manager_rating) if ap.manager_rating > 0 else "Pending", f"{ap.increment_pct}%", ap.status]
        for ap in appraisals
    ]

    required_policy = "NDA & IP Assignment"
    policies_pending = [] if required_policy in accepted_policies else [required_policy]

    return {
        "hrms_leaves_kpis": hrms_leaves_kpis,
        "leave_overlap_cal": cal_events,
        "att_heatmap": {"rows": emp_names, "days": day_labels, "values": att_values},
        "appraisal_rows": appraisal_rows,
        "employee_details": [serialize_employee_360(e) for e in employees],
        "okr_details": [
            {
                "id": o.id,
                "objective": o.objective,
                "owner_name": o.owner_name,
                "quarter": o.quarter,
                "progress_pct": o.progress_pct,
                "status": o.status,
                "key_results": o.key_results or [],
            }
            for o in okrs
        ],
        "appraisal_ids": [ap.id for ap in appraisals],
        "appraisal_details": {
            ap.id: {
                "id": ap.id,
                "employee_name": ap.employee_name,
                "period_label": ap.period_label,
                "self_rating": float(ap.self_rating),
                "self_notes": ap.self_notes,
                "manager_rating": float(ap.manager_rating),
                "manager_notes": ap.manager_notes,
                "increment_pct": ap.increment_pct,
                "status": ap.status,
            }
            for ap in appraisals
        },
        "policies_pending": policies_pending,
        "policies_summary": [{"label": p.policy_name, "percent": p.ack_pct, "badge": p.status} for p in policies],
    }
