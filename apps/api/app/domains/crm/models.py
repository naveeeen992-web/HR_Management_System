"""Module 6: CRM, B2B Sales, Quotations & Client Portal Models (`crm` schema)."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import DateTime, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _uuid() -> str:
    return str(uuid4())


def _utcnow() -> datetime:
    return datetime.now(UTC)


class CrmAccount(Base):
    """Enterprise or institutional client account with verified GSTIN."""

    __tablename__ = "crm_accounts"
    __table_args__ = {"schema": "crm"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(140), unique=True, nullable=False)
    gstin: Mapped[str] = mapped_column(String(20), nullable=False)
    active_projects: Mapped[int] = mapped_column(Integer, default=0)
    total_billed: Mapped[str] = mapped_column(String(32), default="₹0")
    open_tickets: Mapped[int] = mapped_column(Integer, default=0)


class Deal(Base):
    """Outbound sales pipeline deal; moving to `Won` provisions a Project."""

    __tablename__ = "deals"
    __table_args__ = {"schema": "crm"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    account_name: Mapped[str] = mapped_column(String(140), nullable=False)
    value_inr: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    meta_label: Mapped[str] = mapped_column(String(80), default="")
    stage: Mapped[str] = mapped_column(String(32), default="New Lead")
    badge: Mapped[str | None] = mapped_column(String(24), nullable=True)
    provisioned_project_id: Mapped[str | None] = mapped_column(String(36), nullable=True)


class Quotation(Base):
    """Versioned commercial quotation (v1, v2, v3...)."""

    __tablename__ = "quotations"
    __table_args__ = {"schema": "crm"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    quote_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    client_name: Mapped[str] = mapped_column(String(140), nullable=False)
    value_excl_gst: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    created_label: Mapped[str] = mapped_column(String(32), default="Dec 06")
    status: Mapped[str] = mapped_column(String(24), default="Review")


class Contract(Base):
    """Signed MSA, MoA, AMC, or Mutual NDA repository entry."""

    __tablename__ = "contracts"
    __table_args__ = {"schema": "crm"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    document_name: Mapped[str] = mapped_column(String(140), nullable=False)
    counterparty: Mapped[str] = mapped_column(String(140), nullable=False)
    contract_type: Mapped[str] = mapped_column(String(32), nullable=False)
    expires_label: Mapped[str] = mapped_column(String(32), default="—")
    status: Mapped[str] = mapped_column(String(24), default="Pending")


class InteractionLog(Base):
    """Sales/BD interaction log entry."""

    __tablename__ = "interaction_logs"
    __table_args__ = {"schema": "crm"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    actor_name: Mapped[str] = mapped_column(String(100), nullable=False)
    account_name: Mapped[str] = mapped_column(String(140), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    date_label: Mapped[str] = mapped_column(String(32), default="Today")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
