"""Module 5 Router: HRMS, Directory, VisionGate Biometric Webhook, Leave & OKRs."""

from datetime import date
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rbac import ACCESS_RANK, get_role_access_level, require_module_access
from app.core.ws import event_hub
from app.domains.hrms.models import (
    AttendanceLog,
    EmployeeProfile,
    LeaveRequest,
    OKR,
    PolicyAcknowledgment,
)
from app.domains.iam_audit.models import User, WebhookDelivery
from app.domains.infra.models import HardwareAsset

router = APIRouter(prefix="/hrms", tags=["Module 5: HRMS & Attendance"])


class VisionGateCheckinIn(BaseModel):
    user_id: str
    employee_name: str
    checkin_time: str
    source: str = "VISIONGATE"
    mode_detail: str = "Office · face + geofence verified"
    confidence: float = 0.99


class LeaveCreateIn(BaseModel):
    leave_type: str
    days: int = 1
    date_label: str


@router.get("/directory")
async def list_employees(
    _: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List company employee directory."""
    return (await db.scalars(select(EmployeeProfile))).all()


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
    """Ingest verified VisionGate facial-recognition + geofence check-in webhook."""
    settings = get_settings()
    if x_visiongate_secret != settings.visiongate_webhook_secret:
        raise HTTPException(status_code=401, detail="Invalid VisionGate webhook signature")

    today = date.today()
    existing = await db.scalar(
        select(AttendanceLog).where(
            AttendanceLog.user_id == body.user_id,
            AttendanceLog.work_date == today,
        )
    )
    if existing:
        existing.checkin_time = body.checkin_time
        existing.mode_detail = body.mode_detail
        existing.verification_payload = {"confidence": body.confidence}
        log = existing
    else:
        log = AttendanceLog(
            user_id=body.user_id,
            employee_name=body.employee_name,
            work_date=today,
            source=body.source,
            mode_detail=body.mode_detail,
            checkin_time=body.checkin_time,
            verification_payload={"confidence": body.confidence},
        )
        db.add(log)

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
        {"employee_name": body.employee_name, "time": body.checkin_time},
    )
    return {"status": "synced", "employee_name": body.employee_name, "work_date": str(today)}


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
    """Apply for leave (Self access)."""
    req = LeaveRequest(
        reference=f"LV-{uuid4().hex[:6].upper()}",
        employee_name=user.full_name,
        leave_type=body.leave_type,
        days=body.days,
        date_label=body.date_label,
        status="Pending",
    )
    db.add(req)
    await record_audit(
        db,
        actor=user,
        module="HRMS",
        action="Apply leave",
        entity_type="LeaveRequest",
        entity_id=req.reference,
        new_values={"days": body.days, "type": body.leave_type},
        request=request,
    )
    await db.commit()
    return req


@router.get("/okrs")
async def list_okrs(
    _: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List Q4 company OKRs."""
    return (await db.scalars(select(OKR))).all()


@router.get("/policies")
async def list_policies(
    _: Annotated[User, Depends(require_module_access(5, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List mandatory policy acknowledgment progress."""
    return (await db.scalars(select(PolicyAcknowledgment))).all()


@router.get("/offboarding/{person_name}")
async def check_exit_clearance(
    person_name: str,
    _: Annotated[User, Depends(require_module_access(5, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Verify IT asset return clearance before allowing F&F exit settlement."""
    held_assets = (
        await db.scalars(
            select(HardwareAsset).where(
                HardwareAsset.holder_name == person_name,
                HardwareAsset.status == "Active",
            )
        )
    ).all()
    if held_assets:
        return {
            "person": person_name,
            "cleared": False,
            "reason": f"Exit blocked until {', '.join(a.asset_name for a in held_assets)} is returned.",
            "pending_assets": [{"id": a.id, "asset_name": a.asset_name, "serial": a.serial_number} for a in held_assets],
        }
    return {"person": person_name, "cleared": True, "pending_assets": []}

