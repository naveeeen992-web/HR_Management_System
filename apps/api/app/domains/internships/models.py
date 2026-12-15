"""Module 4: Internships & Campus Talent Models (`internships` schema)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text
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
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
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
    github_url: Mapped[str] = mapped_column(String(200), default="")
    portfolio_url: Mapped[str] = mapped_column(String(200), default="")


class InterviewScorecard(Base):
    """Structured interview scorecard linked to an ATS applicant (`ARCHITECTURE.md` §6)."""

    __tablename__ = "interview_scorecards"
    __table_args__ = {"schema": "internships"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    applicant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("internships.applicants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    interviewer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    technical_score: Mapped[int] = mapped_column(Integer, default=4)
    problem_solving_score: Mapped[int] = mapped_column(Integer, default=4)
    communication_score: Mapped[int] = mapped_column(Integer, default=4)
    recommendation: Mapped[str] = mapped_column(String(24), default="Hire")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Intern(Base):
    """Active, onboarding, or alumni intern linked to mentor, onboarding docs, and stipend."""

    __tablename__ = "interns"
    __table_args__ = {"schema": "internships"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    track: Mapped[str] = mapped_column(String(60), nullable=False)
    mentor_name: Mapped[str] = mapped_column(String(100), nullable=False)
    duration_label: Mapped[str] = mapped_column(String(24), nullable=False)
    monthly_stipend: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    github_handle: Mapped[str] = mapped_column(String(80), default="")
    noc_uploaded: Mapped[bool] = mapped_column(Boolean, default=False)
    noc_document_key: Mapped[str] = mapped_column(String(200), default="")
    offer_letter_signed: Mapped[bool] = mapped_column(Boolean, default=False)
    nda_signed: Mapped[bool] = mapped_column(Boolean, default=False)
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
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
    mentor_name: Mapped[str] = mapped_column(String(100), default="Karthik Raja")
    code_quality: Mapped[int] = mapped_column(Integer, default=4)
    punctuality: Mapped[int] = mapped_column(Integer, default=4)
    problem_solving: Mapped[int] = mapped_column(Integer, default=4)
    ownership: Mapped[int] = mapped_column(Integer, default=3)
    ppo_score_pct: Mapped[int] = mapped_column(Integer, default=75)
    eligibility: Mapped[str] = mapped_column(String(24), default="Review")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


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
