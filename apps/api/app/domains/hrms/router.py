"""Module 5 Router: HRMS, Employee 360 KYC, VisionGate BSSID, Regularizations, Leaves, OKRs & Exit Letters."""

import math
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rbac import ACCESS_RANK, get_role_access_level, require_module_access
from app.core.ws import event_hub
from app.domains.hrms.models import (
    AppraisalReview,
    AttendanceLog,
    AttendanceRegularization,
    EmployeeProfile,
    Holiday,
    LeaveRequest,
    LeaveType,
    OKR,
    PolicyAcknowledgment,
    UserPolicyAcceptance,
)
from app.domains.hrms.schemas import (
    AppraisalSubmitIn,
    EmployeeKycUpdateIn,
    HolidayCreateIn,
    LeaveCreateIn,
    MobileCheckinIn,
    OkrProgressUpdateIn,
    PolicyAckIn,
    RegularizationCreateIn,
    RegularizationDecisionIn,
    VisionGateCheckinIn,
)
from app.domains.hrms.service import (
    acknowledge_user_policy,
    apply_leave_with_overlap_check,
    build_relieving_letter_pdf,
    execute_monthly_attendance_lock,
    serialize_employee_360,
    update_employee_kyc,
)
from app.domains.iam_audit.models import User, WebhookDelivery
from app.domains.iam_audit.service import revoke_all_user_sessions
from app.domains.infra.models import HardwareAsset
from app.domains.infra.service import trigger_offboarding_secret_checklist

router = APIRouter(prefix="/hrms", tags=["Module 5: HRMS & Attendance"])


@router.get("/directory")
async def list_employees(
    _: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List company employee directory with masked KYC fields."""
    emps = (await db.scalars(select(EmployeeProfile))).all()
    return [serialize_employee_360(e) for e in emps]


@router.get("/directory/{emp_id}")
async def get_employee_360(
    emp_id: str,
    _: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Return full Employee 360 profile (masked KYC, bank, org, compensation history)."""
    emp = await db.scalar(select(EmployeeProfile).where(EmployeeProfile.id == emp_id))
    if not emp:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    return serialize_employee_360(emp)


@router.patch("/directory/{emp_id}/kyc")
async def patch_employee_kyc(
    emp_id: str,
    body: EmployeeKycUpdateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Encrypt & store sensitive PAN/Aadhaar/Bank KYC details for an employee."""
    level = await get_role_access_level(db, actor.role_name, 5)
    emp = await db.scalar(select(EmployeeProfile).where(EmployeeProfile.id == emp_id))
    if not emp:
        raise HTTPException(status_code=404, detail="Employee profile not found")
    if ACCESS_RANK[level] < ACCESS_RANK["W"] and emp.full_name != actor.full_name:
        raise HTTPException(status_code=403, detail="Cannot edit another employee's KYC profile")
    return await update_employee_kyc(db, emp_id=emp_id, body=body, actor=actor, request=request)


@router.get("/leave-types")
async def list_leave_types(
    _: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List configurable leave quota rules."""
    return (await db.scalars(select(LeaveType))).all()


@router.get("/holidays")
async def list_holidays(
    _: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List Tamil Nadu & company public holidays."""
    return (await db.scalars(select(Holiday))).all()


@router.post("/holidays", status_code=status.HTTP_201_CREATED)
async def create_holiday(
    body: HolidayCreateIn,
    _: Annotated[User, Depends(require_module_access(5, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Add a holiday entry to the regional calendar."""
    hol = Holiday(**body.model_dump())
    db.add(hol)
    await db.commit()
    return hol


@router.get("/attendance")
async def list_attendance(
    user: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List attendance logs; Self-only roles see own check-ins."""
    level = await get_role_access_level(db, user.role_name, 5)
    stmt = select(AttendanceLog)
    if ACCESS_RANK[level] < ACCESS_RANK["R"]:
        stmt = stmt.where(AttendanceLog.employee_name == user.full_name)
    return (await db.scalars(stmt)).all()


@router.post("/webhooks/visiongate", status_code=status.HTTP_201_CREATED)
async def ingest_visiongate_webhook(
    body: VisionGateCheckinIn,
    db: Annotated[AsyncSession, Depends(get_db)],
    x_visiongate_secret: Annotated[str | None, Header()] = None,
):
    """Ingest verified VisionGate facial-recognition + geofence + Wi-Fi BSSID check-in webhook."""
    settings = get_settings()
    if x_visiongate_secret != settings.visiongate_webhook_secret:
        raise HTTPException(status_code=401, detail="Invalid VisionGate webhook signature")

    bssid_verified: bool | None = None
    if body.wifi_bssid is not None and body.source == "VISIONGATE":
        allowed = {b.lower() for b in settings.allowed_office_bssids}
        if body.wifi_bssid.strip().lower() not in allowed:
            raise HTTPException(status_code=403, detail="Unauthorized office Wi-Fi BSSID")
        bssid_verified = True

    today = date.today()
    verification_meta = {
        "confidence": body.confidence,
        "geofence_ok": body.geofence_ok,
        "wifi_bssid": body.wifi_bssid,
        "bssid_verified": bssid_verified,
    }
    existing = await db.scalar(
        select(AttendanceLog).where(
            AttendanceLog.user_id == body.user_id,
            AttendanceLog.work_date == today,
        )
    )
    if existing:
        existing.checkin_time = body.checkin_time
        existing.mode_detail = body.mode_detail
        existing.verification_payload = verification_meta
    else:
        db.add(
            AttendanceLog(
                user_id=body.user_id,
                employee_name=body.employee_name,
                work_date=today,
                source=body.source,
                mode_detail=body.mode_detail,
                checkin_time=body.checkin_time,
                verification_payload=verification_meta,
            )
        )

    db.add(
        WebhookDelivery(
            provider="VisionGate API",
            event_name="attendance.checkin",
            status="Live",
            payload_summary=f"{body.employee_name} @ {body.checkin_time}",
        )
    )
    await db.commit()
    await event_hub.broadcast(
        "hrms.checkin",
        {"employee_name": body.employee_name, "time": body.checkin_time, "bssid_verified": bssid_verified},
    )
    return {
        "status": "synced",
        "employee_name": body.employee_name,
        "work_date": str(today),
        "bssid_verified": bssid_verified,
    }


def _haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


@router.post("/mobile/checkin", status_code=status.HTTP_201_CREATED)
async def mobile_geofenced_checkin(
    body: MobileCheckinIn,
    request: Request,
    user: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Authenticated mobile biometric + GPS geofence + optional Wi-Fi BSSID check-in (supports offline replay)."""
    if not body.biometric_verified:
        raise HTTPException(status_code=403, detail="Device biometric verification required")

    settings = get_settings()
    distance_m = _haversine_meters(
        body.latitude, body.longitude, settings.office_latitude, settings.office_longitude
    )
    if distance_m > settings.office_geofence_radius_meters:
        raise HTTPException(
            status_code=403,
            detail=f"Outside office geofence ({round(distance_m)}m > {settings.office_geofence_radius_meters}m allowed)",
        )

    bssid_verified: bool | None = None
    if body.wifi_bssid:
        allowed = {b.lower() for b in settings.allowed_office_bssids}
        if body.wifi_bssid.strip().lower() not in allowed:
            raise HTTPException(status_code=403, detail="Unauthorized office Wi-Fi BSSID")
        bssid_verified = True

    today = date.today()
    mode_detail = f"Mobile · biometric + geofence ({round(distance_m)}m)"
    if body.offline_recorded_at:
        mode_detail += " · offline-synced"

    verification_meta = {
        "biometric_verified": body.biometric_verified,
        "geofence_ok": True,
        "distance_meters": round(distance_m, 1),
        "wifi_bssid": body.wifi_bssid,
        "bssid_verified": bssid_verified,
        "offline_recorded_at": body.offline_recorded_at,
    }
    existing = await db.scalar(
        select(AttendanceLog).where(
            AttendanceLog.user_id == user.id,
            AttendanceLog.work_date == today,
        )
    )
    if existing:
        existing.checkin_time = body.checkin_time
        existing.source = body.source
        existing.mode_detail = mode_detail
        existing.verification_payload = verification_meta
    else:
        db.add(
            AttendanceLog(
                user_id=user.id,
                employee_name=user.full_name,
                work_date=today,
                source=body.source,
                mode_detail=mode_detail,
                checkin_time=body.checkin_time,
                verification_payload=verification_meta,
            )
        )

    await record_audit(
        db,
        actor=user,
        module="HRMS",
        action="Mobile geofenced check-in",
        entity_type="AttendanceLog",
        entity_id=f"{user.id}:{today}",
        new_values=verification_meta,
        request=request,
    )
    await db.commit()
    await event_hub.broadcast(
        "hrms.checkin",
        {"employee_name": user.full_name, "time": body.checkin_time, "source": body.source},
    )
    return {
        "status": "checked_in",
        "employee_name": user.full_name,
        "work_date": str(today),
        "distance_meters": round(distance_m, 1),
        "bssid_verified": bssid_verified,
        "offline_replayed": bool(body.offline_recorded_at),
    }


@router.get("/regularizations")
async def list_regularizations(
    user: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List attendance late/missed-punch regularization requests."""
    level = await get_role_access_level(db, user.role_name, 5)
    stmt = select(AttendanceRegularization)
    if ACCESS_RANK[level] < ACCESS_RANK["R"]:
        stmt = stmt.where(AttendanceRegularization.employee_name == user.full_name)
    return (await db.scalars(stmt)).all()


@router.post("/regularizations", status_code=status.HTTP_201_CREATED)
async def request_regularization(
    body: RegularizationCreateIn,
    user: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Submit a late check-in or missed punch regularization request."""
    reg = AttendanceRegularization(
        employee_name=user.full_name,
        work_date=body.work_date,
        requested_time=body.requested_time,
        reason=body.reason,
        status="Pending",
    )
    db.add(reg)
    await db.commit()
    return reg


@router.post("/regularizations/{reg_id}/decision")
async def decide_regularization(
    reg_id: str,
    body: RegularizationDecisionIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(5, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Approve or Reject an attendance regularization; Approved entries backfill AttendanceLog."""
    reg = await db.scalar(select(AttendanceRegularization).where(AttendanceRegularization.id == reg_id))
    if not reg:
        raise HTTPException(status_code=404, detail="Regularization request not found")

    reg.status = body.decision
    if body.decision == "Approved":
        user_rec = await db.scalar(select(User).where(User.full_name == reg.employee_name))
        uid = user_rec.id if user_rec else f"reg-{reg.employee_name.lower().replace(' ', '-')}"
        existing = await db.scalar(
            select(AttendanceLog).where(
                AttendanceLog.user_id == uid,
                AttendanceLog.work_date == reg.work_date,
            )
        )
        if existing:
            existing.checkin_time = reg.requested_time
            existing.source = "MANUAL"
            existing.mode_detail = f"Regularized · {reg.reason[:60]}"
        else:
            db.add(
                AttendanceLog(
                    user_id=uid,
                    employee_name=reg.employee_name,
                    work_date=reg.work_date,
                    source="MANUAL",
                    mode_detail=f"Regularized · {reg.reason[:60]}",
                    checkin_time=reg.requested_time,
                    verification_payload={"regularized_by": actor.full_name},
                )
            )
    await record_audit(
        db,
        actor=actor,
        module="HRMS",
        action=f"{body.decision} regularization",
        entity_type="AttendanceRegularization",
        entity_id=reg.id,
        new_values={"status": body.decision},
        request=request,
    )
    await db.commit()
    return reg


@router.post("/attendance/lock")
async def lock_attendance_period(
    actor: Annotated[User, Depends(require_module_access(5, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    period_label: str = "Dec 2026",
):
    """Execute 28th-of-month attendance lock and sync LOP days into finance.payslips."""
    return await execute_monthly_attendance_lock(
        db, period_label=period_label, actor_name=actor.full_name
    )


@router.get("/leaves")
async def list_leaves(
    user: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List leave requests."""
    level = await get_role_access_level(db, user.role_name, 5)
    stmt = select(LeaveRequest)
    if ACCESS_RANK[level] < ACCESS_RANK["R"]:
        stmt = stmt.where(LeaveRequest.employee_name == user.full_name)
    return (await db.scalars(stmt)).all()


@router.post("/leaves", status_code=status.HTTP_201_CREATED)
async def apply_leave(
    body: LeaveCreateIn,
    request: Request,
    user: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Apply for leave and flag >30% concurrent project team overlap."""
    res = await apply_leave_with_overlap_check(db, body=body, user=user, request=request)
    lv: LeaveRequest = res["leave"]
    return {
        "id": lv.id,
        "reference": lv.reference,
        "employee_name": lv.employee_name,
        "leave_type": lv.leave_type,
        "days": lv.days,
        "date_label": lv.date_label,
        "project_team": lv.project_team,
        "status": lv.status,
        "overlap_warning": res["overlap_warning"],
        "overlap_pct": res["overlap_pct"],
        "warning_message": res["warning_message"],
    }


@router.get("/okrs")
async def list_okrs(
    _: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List quarterly company OKRs with key result sliders."""
    return (await db.scalars(select(OKR))).all()


@router.patch("/okrs/{okr_id}")
async def update_okr_progress(
    okr_id: str,
    body: OkrProgressUpdateIn,
    actor: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update OKR key result progress sliders and recalculate overall objective completion."""
    okr = await db.scalar(select(OKR).where(OKR.id == okr_id))
    if not okr:
        raise HTTPException(status_code=404, detail="OKR not found")
    if body.key_results is not None:
        okr.key_results = body.key_results
        if body.key_results:
            avg_pct = round(sum(int(kr.get("progress_pct", 0)) for kr in body.key_results) / len(body.key_results))
            okr.progress_pct = max(0, min(100, avg_pct))
    if body.progress_pct is not None:
        okr.progress_pct = body.progress_pct
    if body.status is not None:
        okr.status = body.status
    else:
        okr.status = "Green" if okr.progress_pct >= 65 else "Amber" if okr.progress_pct >= 35 else "Red"
    await record_audit(
        db,
        actor=actor,
        module="HRMS",
        action="Update OKR progress",
        entity_type="OKR",
        entity_id=okr.objective,
        new_values={"progress_pct": okr.progress_pct, "status": okr.status},
    )
    await db.commit()
    return okr


@router.get("/appraisals")
async def list_appraisals(
    user: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List appraisal reviews; self-only roles see own appraisal."""
    level = await get_role_access_level(db, user.role_name, 5)
    stmt = select(AppraisalReview)
    if ACCESS_RANK[level] < ACCESS_RANK["R"]:
        stmt = stmt.where(AppraisalReview.employee_name == user.full_name)
    return (await db.scalars(stmt)).all()


@router.post("/appraisals", status_code=status.HTTP_201_CREATED)
async def upsert_appraisal(
    body: AppraisalSubmitIn,
    actor: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Submit Self appraisal or Manager rating + increment log in split-pane workflow."""
    level = await get_role_access_level(db, actor.role_name, 5)
    existing = await db.scalar(
        select(AppraisalReview).where(
            AppraisalReview.employee_name == body.employee_name,
            AppraisalReview.period_label == body.period_label,
        )
    )
    if existing:
        existing.self_rating = body.self_rating
        existing.self_notes = body.self_notes
        if ACCESS_RANK[level] >= ACCESS_RANK["W"]:
            if body.manager_rating is not None:
                existing.manager_rating = body.manager_rating
            if body.manager_notes is not None:
                existing.manager_notes = body.manager_notes
            if body.increment_pct is not None:
                existing.increment_pct = body.increment_pct
            existing.status = "Finalized" if (body.manager_rating or Decimal("0")) > 0 else "Review"
        ap = existing
    else:
        ap = AppraisalReview(
            employee_name=body.employee_name,
            period_label=body.period_label,
            self_rating=body.self_rating,
            self_notes=body.self_notes,
            manager_rating=body.manager_rating if (body.manager_rating and ACCESS_RANK[level] >= ACCESS_RANK["W"]) else Decimal("0.0"),
            manager_notes=body.manager_notes or "",
            increment_pct=body.increment_pct if (body.increment_pct and ACCESS_RANK[level] >= ACCESS_RANK["W"]) else 0,
            status="Finalized" if (body.manager_rating and ACCESS_RANK[level] >= ACCESS_RANK["W"]) else "Review",
        )
        db.add(ap)

    if ap.status == "Finalized" and ap.increment_pct > 0:
        emp = await db.scalar(select(EmployeeProfile).where(EmployeeProfile.full_name == body.employee_name))
        if emp:
            hist = list(emp.compensation_history or [])
            hist.append({"date": body.period_label, "ctc": f"+{ap.increment_pct}%", "note": "Appraisal revision"})
            emp.compensation_history = hist

    await db.commit()
    return ap


@router.get("/policies")
async def list_policies(
    user: Annotated[User, Depends(require_module_access(5, "S", enforce_policy=False))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List mandatory policy progress and the caller's personal NDA/IP acceptance status."""
    policies = (await db.scalars(select(PolicyAcknowledgment))).all()
    accepted = {
        a.policy_name
        for a in (
            await db.scalars(select(UserPolicyAcceptance).where(UserPolicyAcceptance.user_id == user.id))
        ).all()
    }
    return {
        "policies": policies,
        "accepted_by_user": sorted(accepted),
        "nda_ip_accepted": ("NDA & IP Assignment" in accepted or "IP Assignment" in accepted),
    }


@router.post("/policies/acknowledge")
async def accept_policy(
    body: PolicyAckIn,
    request: Request,
    user: Annotated[User, Depends(require_module_access(5, "S", enforce_policy=False))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Digitally e-sign mandatory NDA/IP or HR policy to unlock full system access."""
    return await acknowledge_user_policy(
        db,
        user=user,
        policy_name=body.policy_name,
        typed_signature=body.typed_signature,
        request=request,
    )


@router.get("/offboarding/{person_name}")
async def check_exit_clearance(
    person_name: str,
    actor: Annotated[User, Depends(require_module_access(5, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    revoke_sessions: bool = False,
):
    """Verify IT asset return clearance & trigger 90-day / offboarding secret rotation checklist."""
    held_assets = (
        await db.scalars(
            select(HardwareAsset).where(
                HardwareAsset.holder_name == person_name,
                HardwareAsset.status == "Active",
            )
        )
    ).all()
    secret_res = await trigger_offboarding_secret_checklist(db, person_name=person_name)
    session_kill = {"revoked_count": 0}
    if not held_assets and revoke_sessions:
        session_kill = await revoke_all_user_sessions(
            db,
            full_name=person_name,
            actor=actor,
            deactivate_user=True,
            reason="HRMS offboarding clearance completed",
        )
        await db.commit()
    if held_assets:
        return {
            "person": person_name,
            "cleared": False,
            "reason": f"Exit blocked until {', '.join(a.asset_name for a in held_assets)} is returned.",
            "pending_assets": [{"id": a.id, "asset_name": a.asset_name, "serial": a.serial_number} for a in held_assets],
            "secret_rotation_checklist": secret_res["secret_rotation_checklist"],
            "sessions_revoked": 0,
        }
    return {
        "person": person_name,
        "cleared": True,
        "pending_assets": [],
        "secret_rotation_checklist": secret_res["secret_rotation_checklist"],
        "sessions_revoked": session_kill["revoked_count"],
    }


@router.post("/offboarding/{person_name}/finalize")
async def finalize_employee_offboarding(
    person_name: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(5, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Complete offboarding clearance and trigger global session kill-switch + account deactivation."""
    held_assets = (
        await db.scalars(
            select(HardwareAsset).where(
                HardwareAsset.holder_name == person_name,
                HardwareAsset.status == "Active",
            )
        )
    ).all()
    if held_assets:
        raise HTTPException(
            status_code=400,
            detail=f"Offboarding blocked until {', '.join(a.asset_name for a in held_assets)} is returned.",
        )
    secret_res = await trigger_offboarding_secret_checklist(db, person_name=person_name)
    kill_res = await revoke_all_user_sessions(
        db,
        full_name=person_name,
        actor=actor,
        deactivate_user=True,
        reason="HRMS final offboarding kill-switch",
        request=request,
    )
    await db.commit()
    return {
        "person": person_name,
        "cleared": True,
        "sessions_revoked": kill_res["revoked_count"],
        "user_status": kill_res["status"],
        "secret_rotation_checklist": secret_res["secret_rotation_checklist"],
    }


@router.get("/offboarding/{person_name}/relieving-letter")
async def download_relieving_letter_pdf(
    person_name: str,
    _: Annotated[User, Depends(require_module_access(5, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Generate Relieving & Experience Letter PDF after verifying IT asset clearance."""
    held_assets = (
        await db.scalars(
            select(HardwareAsset).where(
                HardwareAsset.holder_name == person_name,
                HardwareAsset.status == "Active",
            )
        )
    ).all()
    if held_assets:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot issue Relieving Letter; pending hardware return: {', '.join(a.asset_name for a in held_assets)}",
        )
    emp = await db.scalar(select(EmployeeProfile).where(EmployeeProfile.full_name == person_name))
    pdf_bytes = build_relieving_letter_pdf(person_name, emp)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="relieving-letter-{person_name.lower().replace(" ", "-")}.pdf"'},
    )
