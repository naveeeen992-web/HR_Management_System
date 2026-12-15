"""Module 2 Pydantic schemas and GSTIN validation helpers."""

import re
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

GSTIN_REGEX = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")


def validate_gstin_format(value: str) -> str:
    """Validate optional 15-character Indian GSTIN format."""
    cleaned = (value or "").strip().upper()
    if cleaned and not GSTIN_REGEX.match(cleaned):
        raise ValueError("Invalid GSTIN format (expected 15 alphanumeric characters)")
    return cleaned


class InvoiceItemIn(BaseModel):
    description: str = Field(min_length=1, max_length=200)
    sac_code: str = Field(default="998314", min_length=4, max_length=16)
    qty: Decimal = Field(gt=0, default=Decimal("1"))
    rate: Decimal = Field(ge=0)


class InvoiceCreateIn(BaseModel):
    invoice_number: str = Field(min_length=3, max_length=40)
    client_name: str = Field(min_length=1, max_length=140)
    client_gstin: str = ""
    supply_type: str = Field(default="INTRA", pattern="^(INTRA|INTER)$")
    due_date: str = "Jan 15"
    status: str = "Draft"
    project_id: str | None = None
    items: list[InvoiceItemIn] = Field(min_length=1)

    @field_validator("client_gstin")
    @classmethod
    def _check_gstin(cls, v: str) -> str:
        return validate_gstin_format(v)


class InvoicePaymentIn(BaseModel):
    amount: Decimal = Field(gt=0)
    payment_mode: Literal["UPI", "NEFT", "RTGS", "CHEQUE"] = "NEFT"
    utr_reference: str = Field(default="", max_length=64)
    account_id: str | None = None
    tds_withheld: Decimal = Field(ge=0, default=Decimal("0.00"))
    payment_date: str = Field(default="Dec 10", max_length=32)


class CreditNoteCreateIn(BaseModel):
    reason: str = Field(min_length=2, max_length=200)
    subtotal: Decimal = Field(gt=0)


class ExpenseCreateIn(BaseModel):
    category: str = Field(min_length=1, max_length=60)
    cost_center: str = Field(default="Overhead", max_length=80)
    amount: Decimal = Field(gt=0)
    expense_type: Literal["CLAIM", "VENDOR_BILL"] = "CLAIM"
    vendor_gstin: str = ""
    input_gst_amount: Decimal = Field(ge=0, default=Decimal("0.00"))
    has_tax_invoice: bool = True
    receipt_key: str = ""
    project_id: str | None = None

    @field_validator("vendor_gstin")
    @classmethod
    def _check_vendor_gstin(cls, v: str) -> str:
        return validate_gstin_format(v)


class BankCsvImportIn(BaseModel):
    csv_text: str = Field(min_length=5)
    account_id: str | None = None


class BankLineMatchIn(BaseModel):
    matched_reference: str = Field(min_length=2, max_length=60)


class GrantSpendIn(BaseModel):
    amount: Decimal = Field(gt=0)
    description: str = Field(min_length=2, max_length=160)


class ExpenseReceiptUploadIn(BaseModel):
    filename: str = Field(min_length=1, max_length=120)
    content_base64: str = Field(min_length=4)
    content_type: str = Field(default="image/jpeg", max_length=80)
