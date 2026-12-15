"""Module 5: HRMS, Directory/KYC, VisionGate Attendance, Leave Governance, OKRs & Exit Models (`hrms` schema)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import JSON, Boolean, Date, DateTime, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _uuid() -> str:
    return str(uuid4())


def _utcnow() -> datetime:
    return datetime.now(UTC)


class EmployeeProfile(Base):
    """Core HR 360 profile with encrypted/masked PAN & Aadhaar KYC and org-chart relationship."""

    __tablename__ = "employee_profiles"
    __table_args__ = {"schema": "hrms"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(120), default="")
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    department: Mapped[str] = mapped_column(String(80), default="Engineering")
    reports_to: Mapped[str] = mapped_column(String(100), default="Founder")
    location: Mapped[str] = mapped_column(String(80), default="Coimbatore")
    phone: Mapped[str] = mapped_column(String(32), default="")
    emergency_contact: Mapped[str] = mapped_column(String(120), default="")
    bank_account_masked: Mapped[str] = mapped_column(String(40), default="XXXXXX4821")
    ifsc_code: Mapped[str] = mapped_column(String(20), default="HDFC0000123")
    pan_encrypted: Mapped[str] = mapped_column(Text, default="")
    aadhaar_encrypted: Mapped[str] = mapped_column(Text, default="")
    pan_masked: Mapped[str] = mapped_column(String(24), default="")
    aadhaar_masked: Mapped[str] = mapped_column(String(24), default="")
    compensation_history: Mapped[list | None] = mapped_column(JSON, nullable=True)
    joined_date: Mapped[str] = mapped_column(String(32), default="Jan 2025")
    status: Mapped[str] = mapped_column(String(24), default="Active")


class AttendanceLog(Base):
    """Daily biometric/geofenced + Wi-Fi BSSID check-in record keyed by (user_id, work_date)."""

    __tablename__ = "attendance_logs"
    __table_args__ = (
        UniqueConstraint("user_id", "work_date", name="uq_attendance_user_date"),
        {"schema": "hrms"},
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    employee_name: Mapped[str] = mapped_column(String(120), nullable=False)
    work_date: Mapped[date] = mapped_column(Date, default=date.today)
    source: Mapped[str] = mapped_column(String(24), default="VISIONGATE")
    mode_detail: Mapped[str] = mapped_column(String(140), default="Office · face + geofence verified")
    checkin_time: Mapped[str] = mapped_column(String(16), default="09:00")
    verification_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AttendanceRegularization(Base):
    """Late check-in or missed punch regularization request workflow."""

    __tablename__ = "attendance_regularizations"
    __table_args__ = {"schema": "hrms"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    employee_name: Mapped[str] = mapped_column(String(120), nullable=False)
    work_date: Mapped[date] = mapped_column(Date, default=date.today)
    requested_time: Mapped[str] = mapped_column(String(16), default="09:00")
    reason: Mapped[str] = mapped_column(String(240), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="Pending")  # Pending | Approved | Rejected
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AttendanceLock(Base):
    """28th-of-month payroll attendance lock snapshot feeding LOP days into finance.payslips."""

    __tablename__ = "attendance_locks"
    __table_args__ = {"schema": "hrms"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    period_label: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    locked_by: Mapped[str] = mapped_column(String(120), nullable=False)
    lop_summary_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="Locked")
    locked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class LeaveType(Base):
    """Configurable leave type quota definition (`ARCHITECTURE.md` §6)."""

    __tablename__ = "leave_types"
    __table_args__ = {"schema": "hrms"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    annual_quota: Mapped[int] = mapped_column(Integer, default=12)
    carry_forward: Mapped[bool] = mapped_column(Boolean, default=False)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=True)


class Holiday(Base):
    """Regional Tamil Nadu & national public holiday calendar (`ARCHITECTURE.md` §6)."""

    __tablename__ = "holidays"
    __table_args__ = {"schema": "hrms"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    holiday_date: Mapped[date] = mapped_column(Date, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    region: Mapped[str] = mapped_column(String(60), default="Tamil Nadu")
    is_optional: Mapped[bool] = mapped_column(Boolean, default=False)


class LeaveRequest(Base):
    """Employee leave request with team overlap check and approval status."""

    __tablename__ = "leave_requests"
    __table_args__ = {"schema": "hrms"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    reference: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    employee_name: Mapped[str] = mapped_column(String(120), nullable=False)
    leave_type: Mapped[str] = mapped_column(String(32), nullable=False)
    days: Mapped[int] = mapped_column(Integer, default=1)
    date_label: Mapped[str] = mapped_column(String(40), nullable=False)
    project_team: Mapped[str] = mapped_column(String(80), default="Core Engineering")
    overlap_warning: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(24), default="Pending")


class OKR(Base):
    """Quarterly company/team Objective and expandable Key Result sliders."""

    __tablename__ = "okrs"
    __table_args__ = {"schema": "hrms"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    objective: Mapped[str] = mapped_column(String(180), nullable=False)
    owner_name: Mapped[str] = mapped_column(String(100), default="Vikram Nair")
    quarter: Mapped[str] = mapped_column(String(24), default="Q4 2026")
    key_results: Mapped[list | None] = mapped_column(JSON, nullable=True)
    progress_pct: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(24), default="Green")


class AppraisalReview(Base):
    """Self and Manager split-pane performance appraisal with salary increment log."""

    __tablename__ = "appraisals"
    __table_args__ = {"schema": "hrms"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    employee_name: Mapped[str] = mapped_column(String(120), nullable=False)
    period_label: Mapped[str] = mapped_column(String(32), default="Q4 2026")
    self_rating: Mapped[Decimal] = mapped_column(Numeric(3, 1), default=Decimal("4.0"))
    self_notes: Mapped[str] = mapped_column(Text, default="")
    manager_rating: Mapped[Decimal] = mapped_column(Numeric(3, 1), default=Decimal("0.0"))
    manager_notes: Mapped[str] = mapped_column(Text, default="")
    increment_pct: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(24), default="Pending")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class PolicyAcknowledgment(Base):
    """Company policy aggregate acknowledgment progress."""

    __tablename__ = "policy_acknowledgments"
    __table_args__ = {"schema": "hrms"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    policy_name: Mapped[str] = mapped_column(String(100), nullable=False)
    ack_pct: Mapped[int] = mapped_column(Integer, default=100)
    status: Mapped[str] = mapped_column(String(24), default="Signed")


class UserPolicyAcceptance(Base):
    """Per-user digital e-signature record enforcing NDA/IP access gate."""

    __tablename__ = "user_policy_acceptances"
    __table_args__ = {"schema": "hrms"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    policy_name: Mapped[str] = mapped_column(String(100), nullable=False)
    signature_hash: Mapped[str] = mapped_column(String(120), nullable=False)
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
