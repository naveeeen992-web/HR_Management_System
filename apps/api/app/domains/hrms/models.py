"""Module 5: HRMS, Attendance & People Operations Models (`hrms` schema)."""

from datetime import UTC, date, datetime
from uuid import uuid4

from sqlalchemy import JSON, Date, DateTime, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _uuid() -> str:
    return str(uuid4())


def _utcnow() -> datetime:
    return datetime.now(UTC)


class EmployeeProfile(Base):
    """Core HR profile and org-chart relationship."""

    __tablename__ = "employee_profiles"
    __table_args__ = {"schema": "hrms"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    reports_to: Mapped[str] = mapped_column(String(100), default="Founder")
    location: Mapped[str] = mapped_column(String(80), default="Coimbatore")
    status: Mapped[str] = mapped_column(String(24), default="Active")


class AttendanceLog(Base):
    """Daily biometric/geofenced check-in record keyed by (user_id, work_date)."""

    __tablename__ = "attendance_logs"
    __table_args__ = (
        UniqueConstraint("user_id", "work_date", name="uq_attendance_user_date"),
        {"schema": "hrms"},
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    employee_name: Mapped[str] = mapped_column(String(120), nullable=False)
    work_date: Mapped[date] = mapped_column(Date, default=date.today)
    source: Mapped[str] = mapped_column(String(24), default="VISIONGATE")  # VISIONGATE | MOBILE_GEO | MANUAL
    mode_detail: Mapped[str] = mapped_column(String(140), default="Office · face + geofence verified")
    checkin_time: Mapped[str] = mapped_column(String(16), default="09:00")
    verification_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class LeaveRequest(Base):
    """Employee leave request with approval status."""

    __tablename__ = "leave_requests"
    __table_args__ = {"schema": "hrms"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    reference: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    employee_name: Mapped[str] = mapped_column(String(120), nullable=False)
    leave_type: Mapped[str] = mapped_column(String(32), nullable=False)
    days: Mapped[int] = mapped_column(Integer, default=1)
    date_label: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="Pending")


class OKR(Base):
    """Quarterly company/team Objective and Key Result tracker."""

    __tablename__ = "okrs"
    __table_args__ = {"schema": "hrms"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    objective: Mapped[str] = mapped_column(String(180), nullable=False)
    progress_pct: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(24), default="Green")


class PolicyAcknowledgment(Base):
    """Company policy signature and compliance progress."""

    __tablename__ = "policy_acknowledgments"
    __table_args__ = {"schema": "hrms"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    policy_name: Mapped[str] = mapped_column(String(100), nullable=False)
    ack_pct: Mapped[int] = mapped_column(Integer, default=100)
    status: Mapped[str] = mapped_column(String(24), default="Signed")

