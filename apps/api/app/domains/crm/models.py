"""Module 6: CRM, B2B Sales, Quotations & Client Portal Models (`crm` schema)."""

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


class Contact(Base):
    """Client point-of-contact mapped to a CRM Account."""

    __tablename__ = "contacts"
    __table_args__ = {"schema": "crm"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    account_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("crm.crm_accounts.id"), nullable=True
    )
    account_name: Mapped[str] = mapped_column(String(140), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    designation: Mapped[str] = mapped_column(String(80), default="")
    email: Mapped[str] = mapped_column(String(140), default="")
    phone: Mapped[str] = mapped_column(String(32), default="")
    linkedin_url: Mapped[str] = mapped_column(String(200), default="")
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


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
    probability_pct: Mapped[int] = mapped_column(Integer, default=20)
    source: Mapped[str] = mapped_column(String(32), default="Outbound")
    badge: Mapped[str | None] = mapped_column(String(24), nullable=True)
    provisioned_project_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Quotation(Base):
    """Versioned commercial quotation (v1, v2, v3...)."""

    __tablename__ = "quotations"
    __table_args__ = {"schema": "crm"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    quote_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    client_name: Mapped[str] = mapped_column(String(140), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    supply_type: Mapped[str] = mapped_column(String(16), default="INTRA")
    value_excl_gst: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    gst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    valid_until: Mapped[str] = mapped_column(String(32), default="30 days")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_label: Mapped[str] = mapped_column(String(32), default="Dec 06")
    status: Mapped[str] = mapped_column(String(24), default="Review")


class QuotationItem(Base):
    """Line item belonging to a versioned Commercial Quotation."""

    __tablename__ = "quotation_items"
    __table_args__ = {"schema": "crm"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    quotation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("crm.quotations.id"), nullable=False
    )
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    sac_code: Mapped[str] = mapped_column(String(16), default="998314")
    qty: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("1.00"))
    rate: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    line_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))


class Contract(Base):
    """Signed MSA, MoA, AMC, or Mutual NDA repository entry."""

    __tablename__ = "contracts"
    __table_args__ = {"schema": "crm"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    document_name: Mapped[str] = mapped_column(String(140), nullable=False)
    counterparty: Mapped[str] = mapped_column(String(140), nullable=False)
    contract_type: Mapped[str] = mapped_column(String(32), nullable=False)
    expires_label: Mapped[str] = mapped_column(String(32), default="—")
    expires_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    amc_value_inr: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    auto_renew_alert: Mapped[bool] = mapped_column(Boolean, default=True)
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
    follow_up_task_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
