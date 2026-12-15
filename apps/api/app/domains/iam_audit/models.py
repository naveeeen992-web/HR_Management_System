"""SQLAlchemy models for `core_iam` and `audit` schemas."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _uuid() -> str:
    return str(uuid4())


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Role(Base):
    """System or custom role definition (8 defaults + custom Admin-defined roles)."""

    __tablename__ = "roles"
    __table_args__ = {"schema": "core_iam"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(String(200), default="")
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by: Mapped[str] = mapped_column(String(120), default="System")


class User(Base):
    """NuvamOS identity record powering RBAC across all 10 modules."""

    __tablename__ = "users"
    __table_args__ = {"schema": "core_iam"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role_name: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mfa_secret: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="Active", nullable=False)
    must_reset_password: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    invited_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    last_active_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class RolePermission(Base):
    """Module x Role permission matrix cell (F=Full, W=Write, R=Read, S=Self, N=None)."""

    __tablename__ = "role_permissions"
    __table_args__ = {"schema": "core_iam"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    role_name: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    module_id: Mapped[int] = mapped_column(Integer, nullable=False)
    module_name: Mapped[str] = mapped_column(String(60), nullable=False)
    access_level: Mapped[str] = mapped_column(String(1), nullable=False)


class UserSession(Base):
    """Active refresh token session bound to IP metadata."""

    __tablename__ = "user_sessions"
    __table_args__ = {"schema": "core_iam"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("core_iam.users.id", ondelete="CASCADE"), nullable=False
    )
    ip_address: Mapped[str] = mapped_column(String(64), default="127.0.0.1")
    user_agent: Mapped[str] = mapped_column(String(200), default="PeopleSync Web")
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AutomationRule(Base):
    """No-code Trigger -> Condition -> Action automation rule."""

    __tablename__ = "automation_rules"
    __table_args__ = {"schema": "core_iam"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    trigger_event: Mapped[str] = mapped_column(String(120), nullable=False)
    condition_expr: Mapped[str] = mapped_column(String(200), nullable=False)
    action_expr: Mapped[str] = mapped_column(String(200), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_fired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditLog(Base):
    """Append-only immutable JSON-diff audit trail."""

    __tablename__ = "audit_logs"
    __table_args__ = {"schema": "audit"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)
    actor_id: Mapped[str] = mapped_column(String(36), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(120), nullable=False)
    ip_address: Mapped[str] = mapped_column(String(64), default="127.0.0.1")
    module: Mapped[str] = mapped_column(String(60), nullable=False)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(80), nullable=False)
    old_values: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    new_values: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class NotificationItem(Base):
    """System alert and SLA notification queue."""

    __tablename__ = "notification_queue"
    __table_args__ = {"schema": "audit"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    module_id: Mapped[int] = mapped_column(Integer, nullable=False)
    tab_index: Mapped[int] = mapped_column(Integer, default=0)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class WebhookDelivery(Base):
    """Inbound/outbound webhook delivery log."""

    __tablename__ = "webhook_deliveries"
    __table_args__ = {"schema": "audit"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    provider: Mapped[str] = mapped_column(String(60), nullable=False)
    event_name: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    payload_summary: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class BackupSnapshot(Base):
    """Verified database backup snapshot and restore integrity record."""

    __tablename__ = "backup_snapshots"
    __table_args__ = {"schema": "core_iam"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    engine: Mapped[str] = mapped_column(String(24), nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(260), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    restore_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    tables_verified: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rpo_target: Mapped[str] = mapped_column(String(32), default="< 24h")
    status: Mapped[str] = mapped_column(String(32), default="Verified")
    triggered_by: Mapped[str] = mapped_column(String(120), default="Celery Beat")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

