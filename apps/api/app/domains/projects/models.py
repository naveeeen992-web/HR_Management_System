"""Module 3: Project Delivery, Engineering & R&D Models (`projects` schema)."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _uuid() -> str:
    return str(uuid4())


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Project(Base):
    """Client SOW delivery or Internal Product R&D engagement."""

    __tablename__ = "projects"
    __table_args__ = {"schema": "projects"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    project_type: Mapped[str] = mapped_column(String(24), nullable=False)  # CLIENT | INTERNAL_PRODUCT
    client_name: Mapped[str | None] = mapped_column(String(140), nullable=True)
    lead_name: Mapped[str] = mapped_column(String(100), nullable=False)
    quoted_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("200.00"))
    logged_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    budget_burn_pct: Mapped[int] = mapped_column(Integer, default=0)
    health: Mapped[str] = mapped_column(String(24), default="Green")  # Green | Amber | Red
    deal_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Milestone(Base):
    """Contractual or roadmap milestone linked to invoicing."""

    __tablename__ = "milestones"
    __table_args__ = {"schema": "projects"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.projects.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    due_date: Mapped[str] = mapped_column(String(32), default="TBD")
    status: Mapped[str] = mapped_column(String(24), default="Upcoming")


class ChangeRequest(Base):
    """Out-of-scope client Change Request with commercial impact."""

    __tablename__ = "change_requests"
    __table_args__ = {"schema": "projects"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.projects.id", ondelete="CASCADE"), nullable=False
    )
    description: Mapped[str] = mapped_column(String(240), nullable=False)
    extra_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(24), default="Pending")


class Sprint(Base):
    """Engineering sprint container."""

    __tablename__ = "sprints"
    __table_args__ = {"schema": "projects"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    date_range: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="Active")


class Task(Base):
    """Kanban sprint ticket linked to projects, interns, and time logs."""

    __tablename__ = "tasks"
    __table_args__ = {"schema": "projects"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    project_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    sprint_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    stage: Mapped[str] = mapped_column(String(32), default="Backlog")
    story_points: Mapped[int] = mapped_column(Integer, default=3)
    priority: Mapped[str | None] = mapped_column(String(24), nullable=True)
    assignee_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    task_type: Mapped[str] = mapped_column(String(16), default="Story")
    pr_url: Mapped[str] = mapped_column(String(240), default="")
    due_label: Mapped[str] = mapped_column(String(32), default="")


class TimeLog(Base):
    """Billable or R&D hours logged against a task."""

    __tablename__ = "time_logs"
    __table_args__ = {"schema": "projects"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    task_code: Mapped[str] = mapped_column(String(24), nullable=False)
    user_name: Mapped[str] = mapped_column(String(100), nullable=False)
    hours: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    billable: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    logged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Release(Base):
    """Production/Staging deployment release record."""

    __tablename__ = "releases"
    __table_args__ = {"schema": "projects"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    project_name: Mapped[str] = mapped_column(String(140), default="VisionGate v2.4")
    environment: Mapped[str] = mapped_column(String(32), nullable=False)
    release_date: Mapped[str] = mapped_column(String(32), nullable=False)
    uat_status: Mapped[str] = mapped_column(String(24), default="—")
    status: Mapped[str] = mapped_column(String(24), default="In Progress")
    changelog_notes: Mapped[str] = mapped_column(Text, default="")
    rollback_plan: Mapped[str] = mapped_column(Text, default="")
    signed_off_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TaskComment(Base):
    """Persistent engineering discussion note on a sprint task."""

    __tablename__ = "task_comments"
    __table_args__ = {"schema": "projects"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    task_code: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    author_name: Mapped[str] = mapped_column(String(100), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class RiceFeature(Base):
    """R&D product backlog item prioritized by RICE score."""

    __tablename__ = "rice_features"
    __table_args__ = {"schema": "projects"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_name: Mapped[str] = mapped_column(String(140), default="VisionGate v2.4")
    feature_name: Mapped[str] = mapped_column(String(160), nullable=False)
    reach: Mapped[int] = mapped_column(Integer, default=100)
    impact: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=Decimal("2.00"))
    confidence: Mapped[int] = mapped_column(Integer, default=80)
    effort: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("2.00"))
    rice_score: Mapped[int] = mapped_column(Integer, default=80)
    status: Mapped[str] = mapped_column(String(24), default="Proposed")


class RoadmapItem(Base):
    """Internal R&D product roadmap milestone."""

    __tablename__ = "roadmap_items"
    __table_args__ = {"schema": "projects"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    product_name: Mapped[str] = mapped_column(String(120), default="VisionGate AI")
    version_label: Mapped[str] = mapped_column(String(140), nullable=False)
    progress_pct: Mapped[int] = mapped_column(Integer, default=0)
    health: Mapped[str] = mapped_column(String(24), default="Green")


class BugReport(Base):
    """QA bug severity triage record linked to project & owner."""

    __tablename__ = "bug_reports"
    __table_args__ = {"schema": "projects"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    project_name: Mapped[str] = mapped_column(String(140), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="Medium")  # Critical | High | Medium | Low
    owner_name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="Open")  # Open | In Progress | Resolved | Done
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

