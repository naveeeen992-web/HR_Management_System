"""Module 2: Finance, Accounting, GST, Payroll & Grant Ledger Models (`finance` schema)."""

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


class Account(Base):
    """Bank, cash, escrow, or general ledger account."""

    __tablename__ = "accounts"
    __table_args__ = {"schema": "finance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    account_type: Mapped[str] = mapped_column(String(32), nullable=False)  # BANK | ESCROW | CASH | GL
    balance: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    currency: Mapped[str] = mapped_column(String(8), default="INR")


class JournalEntry(Base):
    """Double-entry accounting journal header."""

    __tablename__ = "journal_entries"
    __table_args__ = {"schema": "finance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    entry_date: Mapped[date] = mapped_column(Date, default=date.today)
    reference: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class JournalLine(Base):
    """Balanced debit/credit line linked to an account."""

    __tablename__ = "journal_lines"
    __table_args__ = {"schema": "finance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    journal_entry_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("finance.journal_entries.id", ondelete="CASCADE"), nullable=False
    )
    account_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("finance.accounts.id"), nullable=False
    )
    debit: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    credit: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))


class Invoice(Base):
    """GST-compliant tax invoice (CGST+SGST 9%+9% or IGST 18%, TDS 10%)."""

    __tablename__ = "invoices"
    __table_args__ = {"schema": "finance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    invoice_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    client_name: Mapped[str] = mapped_column(String(140), nullable=False)
    client_gstin: Mapped[str] = mapped_column(String(20), default="")
    project_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    supply_type: Mapped[str] = mapped_column(String(16), default="INTRA")  # INTRA | INTER
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    cgst: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    sgst: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    igst: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    tds_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    net_receivable: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    due_date: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="Draft")  # Draft | Sent | Paid | Overdue
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class InvoiceItem(Base):
    """Line item belonging to an invoice."""

    __tablename__ = "invoice_items"
    __table_args__ = {"schema": "finance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    invoice_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("finance.invoices.id", ondelete="CASCADE"), nullable=False
    )
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    sac_code: Mapped[str] = mapped_column(String(16), default="998314")
    qty: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("1.00"))
    rate: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)


class Expense(Base):
    """Employee/intern expense claim or vendor payable bill."""

    __tablename__ = "expenses"
    __table_args__ = {"schema": "finance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    reference: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    expense_type: Mapped[str] = mapped_column(String(24), default="CLAIM")  # CLAIM | VENDOR_BILL
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    submitted_by: Mapped[str] = mapped_column(String(100), nullable=False)
    cost_center: Mapped[str] = mapped_column(String(80), default="Overhead")
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    tds_deducted: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    vendor_gstin: Mapped[str] = mapped_column(String(20), default="")
    input_gst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    has_tax_invoice: Mapped[bool] = mapped_column(Boolean, default=True)
    receipt_key: Mapped[str] = mapped_column(String(200), default="")
    project_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    payout_status: Mapped[str] = mapped_column(String(24), default="Unqueued")  # Unqueued | NEFT_Queued | Paid
    status: Mapped[str] = mapped_column(String(24), default="Pending")


class PayrollRun(Base):
    """Monthly payroll and intern stipend run."""

    __tablename__ = "payroll_runs"
    __table_args__ = {"schema": "finance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    period_label: Mapped[str] = mapped_column(String(32), nullable=False)
    total_payout: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(24), default="Draft")


class Payslip(Base):
    """Individual staff salary or intern stipend payslip."""

    __tablename__ = "payslips"
    __table_args__ = {"schema": "finance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    payroll_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("finance.payroll_runs.id", ondelete="CASCADE"), nullable=False
    )
    recipient_name: Mapped[str] = mapped_column(String(120), nullable=False)
    recipient_type: Mapped[str] = mapped_column(String(24), nullable=False)  # Staff | Intern
    payable_days: Mapped[int] = mapped_column(Integer, default=30)
    lop_days: Mapped[int] = mapped_column(Integer, default=0)
    gross_pay: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    pf_deduction: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    pt_deduction: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    tds_deduction: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    net_pay: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="Draft")


class GrantLedger(Base):
    """Ring-fenced government grant budget head and matching contribution ledger."""

    __tablename__ = "grant_ledgers"
    __table_args__ = {"schema": "finance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    grant_name: Mapped[str] = mapped_column(String(120), nullable=False)
    budget_head: Mapped[str] = mapped_column(String(60), nullable=False)
    allocated_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    utilized_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    health: Mapped[str] = mapped_column(String(24), default="Green")


class Payment(Base):
    """Partial/full invoice receipt or vendor NEFT payout settled through a bank account."""

    __tablename__ = "payments"
    __table_args__ = {"schema": "finance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    direction: Mapped[str] = mapped_column(String(16), default="INFLOW")  # INFLOW | OUTFLOW
    invoice_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    expense_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    account_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    payment_mode: Mapped[str] = mapped_column(String(16), default="NEFT")  # UPI | NEFT | RTGS | CHEQUE
    utr_reference: Mapped[str] = mapped_column(String(64), default="")
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    tds_withheld: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    payment_date: Mapped[str] = mapped_column(String(32), default="Dec 10")
    recon_status: Mapped[str] = mapped_column(String(24), default="Matched")  # Matched | Pending
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class BankStatementLine(Base):
    """Imported bank statement CSV line matched against ERP invoices, expenses, or payments."""

    __tablename__ = "bank_statement_lines"
    __table_args__ = {"schema": "finance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    account_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    txn_date: Mapped[str] = mapped_column(String(32), nullable=False)
    narration: Mapped[str] = mapped_column(String(200), nullable=False)
    utr_reference: Mapped[str] = mapped_column(String(64), default="")
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    direction: Mapped[str] = mapped_column(String(16), default="INFLOW")  # INFLOW | OUTFLOW
    matched_reference: Mapped[str] = mapped_column(String(60), default="Unmatched")
    status: Mapped[str] = mapped_column(String(24), default="Pending")  # Matched | Pending | Paid
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class CreditNote(Base):
    """GST Credit Note reducing receivable balance on an issued tax invoice."""

    __tablename__ = "credit_notes"
    __table_args__ = {"schema": "finance"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    credit_note_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    invoice_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("finance.invoices.id", ondelete="CASCADE"), nullable=False
    )
    reason: Mapped[str] = mapped_column(String(200), nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    cgst: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    sgst: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    igst: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

