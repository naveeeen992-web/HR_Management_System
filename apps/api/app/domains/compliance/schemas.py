"""Module 7 Pydantic schemas for Grants, Knowledge Partners KYC, Tranche Gate, Statutory & Legal Vault."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class GrantCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=140)
    scheme_code: str = Field(default="EDII-TN", max_length=60)
    sanctioned_amount: Decimal = Field(gt=0)
    received_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    company_match_pct: int = Field(default=20, ge=0, le=100)
    knowledge_partner_id: str | None = None
    status_detail: str = "Applied"
    status: Literal["Active", "Review", "Done"] = "Active"


class PartnerCreateIn(BaseModel):
    partner_name: str = Field(min_length=2, max_length=140)
    partner_type: str = Field(default="College", max_length=40)
    contact_person: str = Field(min_length=2, max_length=120)
    validity: str = Field(default="Jun 2028", max_length=40)
    bank_account_number: str = Field(default="", max_length=40)
    ifsc_code: str = Field(default="", max_length=20)
    cancelled_cheque_uploaded: bool = False
    cancelled_cheque_ref: str = Field(default="", max_length=160)


class PartnerKycVerifyIn(BaseModel):
    bank_account_number: str = Field(min_length=6, max_length=40)
    ifsc_code: str = Field(min_length=11, max_length=20)
    cancelled_cheque_ref: str = Field(min_length=3, max_length=160)


class TrancheDispatchIn(BaseModel):
    tracking_id: str = Field(min_length=3, max_length=60)
    status: str = "In Progress"
    dispatched_label: str = "Today"
    uc_uploaded: bool | None = None
    soe_uploaded: bool | None = None
    audit_report_uploaded: bool | None = None


class TrancheArtifactsIn(BaseModel):
    uc_uploaded: bool
    soe_uploaded: bool
    audit_report_uploaded: bool


class ObligationUpdateIn(BaseModel):
    status: str
    srn_arn: str | None = None


class VaultFileUploadIn(BaseModel):
    filename: str = Field(min_length=2, max_length=160)
    content_base64: str = Field(min_length=1)
    content_type: str = "text/plain"


class VaultShareRequestIn(BaseModel):
    file_id: str | None = None
    recipient: str = "External Auditor"
    expires_seconds: int = Field(default=900, ge=60, le=86400)
