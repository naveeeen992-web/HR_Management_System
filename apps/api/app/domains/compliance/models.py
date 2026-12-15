"""Module 7: Grants, Institutional Partnerships & Corporate Compliance Models (`compliance` schema)."""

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


class Grant(Base):
    """Government R&D grant scheme (EDII-TN IVP, StartupTN, MSME)."""

    __tablename__ = "grants"
    __table_args__ = {"schema": "compliance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    scheme_code: Mapped[str] = mapped_column(String(60), default="EDII-TN")
    sanctioned_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    received_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    company_match_pct: Mapped[int] = mapped_column(Integer, default=20)
    knowledge_partner_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    status_detail: Mapped[str] = mapped_column(String(80), default="Applied")
    status: Mapped[str] = mapped_column(String(24), default="Active")


class GrantTranche(Base):
    """Grant milestone tranche, artifact gate flags, and physical courier dispatch tracking."""

    __tablename__ = "grant_tranches"
    __table_args__ = {"schema": "compliance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    grant_name: Mapped[str] = mapped_column(String(140), nullable=False)
    tranche_label: Mapped[str] = mapped_column(String(120), nullable=False)
    progress_pct: Mapped[int] = mapped_column(Integer, default=0)
    tracking_id: Mapped[str] = mapped_column(String(60), default="—")
    dispatched_label: Mapped[str] = mapped_column(String(32), default="—")
    uc_uploaded: Mapped[bool] = mapped_column(Boolean, default=False)
    soe_uploaded: Mapped[bool] = mapped_column(Boolean, default=False)
    audit_report_uploaded: Mapped[bool] = mapped_column(Boolean, default=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="Upcoming")


class KnowledgePartner(Base):
    """Academic/incubator MoU directory with bank KYC & cancelled cheque verification."""

    __tablename__ = "knowledge_partners"
    __table_args__ = {"schema": "compliance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    partner_name: Mapped[str] = mapped_column(String(140), nullable=False)
    partner_type: Mapped[str] = mapped_column(String(40), nullable=False)
    contact_person: Mapped[str] = mapped_column(String(120), nullable=False)
    validity: Mapped[str] = mapped_column(String(40), nullable=False)
    bank_account_masked: Mapped[str] = mapped_column(String(40), default="")
    ifsc_code: Mapped[str] = mapped_column(String(20), default="")
    cancelled_cheque_key: Mapped[str] = mapped_column(String(160), default="")
    cancelled_cheque_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(24), default="Active")


class ComplianceObligation(Base):
    """ROC, GST, TDS, Advance Tax, and DPIIT/MSME statutory filing countdown."""

    __tablename__ = "compliance_obligations"
    __table_args__ = {"schema": "compliance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    form_name: Mapped[str] = mapped_column(String(80), nullable=False)
    period: Mapped[str] = mapped_column(String(40), nullable=False)
    category: Mapped[str] = mapped_column(String(24), default="ROC")
    owner: Mapped[str] = mapped_column(String(60), nullable=False)
    due_label: Mapped[str] = mapped_column(String(40), nullable=False)
    month_num: Mapped[int] = mapped_column(Integer, default=12)
    due_day: Mapped[int] = mapped_column(Integer, default=20)
    window_label: Mapped[str] = mapped_column(String(40), nullable=False)
    srn_arn: Mapped[str] = mapped_column(String(60), default="—")
    status: Mapped[str] = mapped_column(String(24), default="Upcoming")


class LegalDocument(Base):
    """Encrypted legal vault folder/object reference."""

    __tablename__ = "legal_documents"
    __table_args__ = {"schema": "compliance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    folder_name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(String(140), nullable=False)
    file_count: Mapped[int] = mapped_column(Integer, default=1)
    s3_key_prefix: Mapped[str] = mapped_column(String(140), default="legal/")


class VaultFile(Base):
    """Encrypted Legal Vault document stored with OCI/S3 key and integrity hash."""

    __tablename__ = "legal_vault_files"
    __table_args__ = {"schema": "compliance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    folder_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("compliance.legal_documents.id"), nullable=False
    )
    filename: Mapped[str] = mapped_column(String(160), nullable=False)
    content_type: Mapped[str] = mapped_column(String(80), default="text/plain")
    byte_size: Mapped[int] = mapped_column(Integer, default=0)
    s3_object_key: Mapped[str] = mapped_column(String(240), nullable=False)
    encrypted_payload: Mapped[str] = mapped_column(Text, default="")
    sha256_hash: Mapped[str] = mapped_column(String(64), default="")
    uploaded_by: Mapped[str] = mapped_column(String(120), default="Founder")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
