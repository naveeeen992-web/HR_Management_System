"""Module 8: IT Assets, Cloud Infrastructure & DevOps Models (`infra` schema)."""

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


class HardwareAsset(Base):
    """Company laptop, test device, or biometric kit custody record."""

    __tablename__ = "hardware_assets"
    __table_args__ = {"schema": "infra"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    asset_name: Mapped[str] = mapped_column(String(140), nullable=False)
    serial_number: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    holder_name: Mapped[str] = mapped_column(String(100), nullable=False)
    warranty_until: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="Active")


class AssetAssignment(Base):
    """Auditable custody log linking hardware assets to employees and handover PDFs."""

    __tablename__ = "asset_assignments"
    __table_args__ = {"schema": "infra"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    asset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("infra.hardware_assets.id", ondelete="CASCADE"), nullable=False
    )
    asset_name: Mapped[str] = mapped_column(String(140), nullable=False)
    holder_name: Mapped[str] = mapped_column(String(100), nullable=False)
    assigned_by: Mapped[str] = mapped_column(String(100), default="IT Admin")
    condition_notes: Mapped[str] = mapped_column(String(200), default="Good working condition")
    handover_pdf_issued: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(24), default="Active")
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ServerGpuNode(Base):
    """On-prem GPU node or build workstation telemetry."""

    __tablename__ = "servers_gpu_nodes"
    __table_args__ = {"schema": "infra"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    specs: Mapped[str] = mapped_column(String(120), nullable=False)
    services: Mapped[str] = mapped_column(String(140), nullable=False)
    gpu_pct: Mapped[int] = mapped_column(Integer, default=0)
    disk_pct: Mapped[int] = mapped_column(Integer, default=0)
    ram_pct: Mapped[int] = mapped_column(Integer, default=0)
    cpu_temp_c: Mapped[int] = mapped_column(Integer, default=48)
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="Healthy")


class CloudResource(Base):
    """Cloud VM/managed service mapped to internal or client project."""

    __tablename__ = "cloud_resources"
    __table_args__ = {"schema": "infra"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    resource_name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    project_tag: Mapped[str] = mapped_column(String(100), nullable=False)
    monthly_cost_inr: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    sync_source: Mapped[str] = mapped_column(String(40), default="API")
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DomainSslLicense(Base):
    """Domain, SSL certificate, or developer license expiry tracker."""

    __tablename__ = "domains_ssl"
    __table_args__ = {"schema": "infra"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    item_name: Mapped[str] = mapped_column(String(140), nullable=False)
    vendor: Mapped[str] = mapped_column(String(80), nullable=False)
    expires_label: Mapped[str] = mapped_column(String(40), nullable=False)
    auto_renew: Mapped[str] = mapped_column(String(24), default="Active")


class SaasLicense(Base):
    """SaaS seat allocation & monthly subscription cost inventory."""

    __tablename__ = "saas_licenses"
    __table_args__ = {"schema": "infra"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tool_name: Mapped[str] = mapped_column(String(120), nullable=False)
    vendor: Mapped[str] = mapped_column(String(80), nullable=False)
    seat_count: Mapped[int] = mapped_column(Integer, default=1)
    assigned_to: Mapped[str] = mapped_column(String(140), default="Core Team")
    monthly_cost_inr: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    renewal_label: Mapped[str] = mapped_column(String(40), default="Monthly")
    auto_renew: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(24), default="Active")


class SecretMetadata(Base):
    """Zero-plaintext metadata index for production secrets and rotation tracking."""

    __tablename__ = "secrets_metadata"
    __table_args__ = {"schema": "infra"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    key_name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    environment: Mapped[str] = mapped_column(String(24), default="prod")
    owner: Mapped[str] = mapped_column(String(80), nullable=False)
    last_rotated: Mapped[str] = mapped_column(String(32), nullable=False)
    last_rotated_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    rotation_interval_days: Mapped[int] = mapped_column(Integer, default=90)
    status: Mapped[str] = mapped_column(String(24), default="Active")


class Incident(Base):
    """Production uptime status and incident post-mortem."""

    __tablename__ = "incidents"
    __table_args__ = {"schema": "infra"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    service_name: Mapped[str] = mapped_column(String(100), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="Medium")
    mttr_label: Mapped[str] = mapped_column(String(40), nullable=False)
    root_cause: Mapped[str] = mapped_column(String(200), nullable=False)
    timeline_notes: Mapped[str] = mapped_column(Text, default="")
    action_items: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(24), default="Resolved")

