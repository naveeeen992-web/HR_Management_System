"""Module 8: IT Assets, Cloud Infrastructure & DevOps Models (`infra` schema)."""

from decimal import Decimal
from uuid import uuid4

from sqlalchemy import Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _uuid() -> str:
    return str(uuid4())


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


class DomainSslLicense(Base):
    """Domain, SSL certificate, or developer license expiry tracker."""

    __tablename__ = "domains_ssl"
    __table_args__ = {"schema": "infra"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    item_name: Mapped[str] = mapped_column(String(140), nullable=False)
    vendor: Mapped[str] = mapped_column(String(80), nullable=False)
    expires_label: Mapped[str] = mapped_column(String(40), nullable=False)
    auto_renew: Mapped[str] = mapped_column(String(24), default="Active")


class SecretMetadata(Base):
    """Zero-plaintext metadata index for production secrets and rotation tracking."""

    __tablename__ = "secrets_metadata"
    __table_args__ = {"schema": "infra"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    key_name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    environment: Mapped[str] = mapped_column(String(24), default="prod")
    owner: Mapped[str] = mapped_column(String(80), nullable=False)
    last_rotated: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="Active")


class Incident(Base):
    """Production uptime status and incident post-mortem."""

    __tablename__ = "incidents"
    __table_args__ = {"schema": "infra"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    service_name: Mapped[str] = mapped_column(String(100), nullable=False)
    mttr_label: Mapped[str] = mapped_column(String(40), nullable=False)
    root_cause: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="Resolved")

