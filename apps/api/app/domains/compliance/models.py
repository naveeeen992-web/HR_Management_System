"""Module 7: Grants, Institutional Partnerships & Corporate Compliance Models (`compliance` schema)."""

from decimal import Decimal
from uuid import uuid4

from sqlalchemy import Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _uuid() -> str:
    return str(uuid4())


class Grant(Base):
    """Government R&D grant scheme (EDII-TN IVP, StartupTN, MSME)."""

    __tablename__ = "grants"
    __table_args__ = {"schema": "compliance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    sanctioned_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    received_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    status_detail: Mapped[str] = mapped_column(String(80), default="Applied")
    status: Mapped[str] = mapped_column(String(24), default="Active")


class GrantTranche(Base):
    """Grant milestone tranche and physical courier dispatch tracking."""

    __tablename__ = "grant_tranches"
    __table_args__ = {"schema": "compliance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    grant_name: Mapped[str] = mapped_column(String(140), nullable=False)
    tranche_label: Mapped[str] = mapped_column(String(120), nullable=False)
    progress_pct: Mapped[int] = mapped_column(Integer, default=0)
    tracking_id: Mapped[str] = mapped_column(String(60), default="—")
    status: Mapped[str] = mapped_column(String(24), default="Upcoming")


class KnowledgePartner(Base):
    """Academic/incubator MoU directory."""

    __tablename__ = "knowledge_partners"
    __table_args__ = {"schema": "compliance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    partner_name: Mapped[str] = mapped_column(String(140), nullable=False)
    partner_type: Mapped[str] = mapped_column(String(40), nullable=False)
    contact_person: Mapped[str] = mapped_column(String(120), nullable=False)
    validity: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="Active")


class ComplianceObligation(Base):
    """ROC, GST, TDS, and MSME statutory filing countdown."""

    __tablename__ = "compliance_obligations"
    __table_args__ = {"schema": "compliance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    form_name: Mapped[str] = mapped_column(String(80), nullable=False)
    period: Mapped[str] = mapped_column(String(40), nullable=False)
    owner: Mapped[str] = mapped_column(String(60), nullable=False)
    due_label: Mapped[str] = mapped_column(String(40), nullable=False)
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
