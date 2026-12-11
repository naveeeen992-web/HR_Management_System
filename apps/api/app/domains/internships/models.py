"""Module 4: Internships & Campus Talent Models (`internships` schema)."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _uuid() -> str:
    return str(uuid4())


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Cohort(Base):
    """Internship batch cohort (e.g., W25, S26, W26)."""

    __tablename__ = "cohorts"
    __table_args__ = {"schema": "internships"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    progress_pct: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(24), default="Active")


class Applicant(Base):
    """ATS Kanban applicant record."""

    __tablename__ = "applicants"
    __table_args__ = {"schema": "internships"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    college_track: Mapped[str] = mapped_column(String(120), nullable=False)
    cohort_code: Mapped[str] = mapped_column(String(24), default="W26")
    stage: Mapped[str] = mapped_column(String(32), default="Applied")
    badge: Mapped[str | None] = mapped_column(String(24), nullable=True)


class Intern(Base):
    """Active or alumni intern linked to mentor and stipend."""

    __tablename__ = "interns"
    __table_args__ = {"schema": "internships"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    track: Mapped[str] = mapped_column(String(60), nullable=False)
    mentor_name: Mapped[str] = mapped_column(String(100), nullable=False)
    duration_label: Mapped[str] = mapped_column(String(24), nullable=False)
    monthly_stipend: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(24), default="Active")


class InternStandup(Base):
    """Daily EOD standup log submitted by an intern."""

    __tablename__ = "intern_standups"
    __table_args__ = {"schema": "internships"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    intern_name: Mapped[str] = mapped_column(String(120), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class MentorReview(Base):
    """Bi-weekly 1-5 competency rubric and PPO conversion score."""

    __tablename__ = "mentor_reviews"
    __table_args__ = {"schema": "internships"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    intern_name: Mapped[str] = mapped_column(String(120), nullable=False)
    code_quality: Mapped[int] = mapped_column(Integer, default=4)
    punctuality: Mapped[int] = mapped_column(Integer, default=4)
    problem_solving: Mapped[int] = mapped_column(Integer, default=4)
    ownership: Mapped[int] = mapped_column(Integer, default=3)
    ppo_score_pct: Mapped[int] = mapped_column(Integer, default=75)
    eligibility: Mapped[str] = mapped_column(String(24), default="Review")


class Certificate(Base):
    """Tamper-evident completion certificate or LoR verifiable via QR code."""

    __tablename__ = "certificates"
    __table_args__ = {"schema": "internships"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    cert_verification_code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    intern_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("internships.interns.id"), nullable=True
    )
    intern_name: Mapped[str] = mapped_column(String(120), nullable=False)
    track: Mapped[str] = mapped_column(String(60), default="Full-Stack")
    cert_type: Mapped[str] = mapped_column(String(32), default="Completion")
    status: Mapped[str] = mapped_column(String(24), default="Queued")
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

