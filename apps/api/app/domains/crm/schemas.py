"""Module 6 Pydantic schemas for CRM Contacts, CSV Lead Import, Deals, Quotations & Client Portal."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class DealCreateIn(BaseModel):
    title: str = Field(min_length=2, max_length=140)
    account_name: str = Field(min_length=2, max_length=140)
    value_inr: Decimal = Field(gt=0)
    meta_label: str = "Outbound"
    stage: str = "New Lead"
    probability_pct: int = Field(default=20, ge=0, le=100)
    source: str = "Outbound"


class DealUpdateIn(BaseModel):
    probability_pct: int | None = Field(default=None, ge=0, le=100)
    value_inr: Decimal | None = Field(default=None, gt=0)
    meta_label: str | None = None
    stage: str | None = None


class DealStageIn(BaseModel):
    stage: str
    lead_name: str = "Karthik Raja"


class ContactCreateIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    designation: str = ""
    email: str = ""
    phone: str = ""
    linkedin_url: str = ""
    is_primary: bool = False


class LeadImportCsvIn(BaseModel):
    csv_text: str = Field(min_length=5)
    source: Literal["LinkedIn", "Apollo", "Crunchbase", "Auto"] = "Auto"


class QuotationLineIn(BaseModel):
    description: str = Field(min_length=1, max_length=200)
    sac_code: str = "998314"
    qty: Decimal = Field(gt=0, default=Decimal("1.00"))
    rate: Decimal = Field(ge=0)


class QuotationIn(BaseModel):
    quote_code: str = Field(min_length=2, max_length=40)
    client_name: str = Field(min_length=2, max_length=140)
    subtotal_inr: Decimal = Field(gt=0)
    supply_type: Literal["INTRA", "INTER"] = "INTRA"
    valid_until: str = "30 days"
    notes: str = ""
    items: list[QuotationLineIn] = []
    bump_version: bool = False


class ContractCreateIn(BaseModel):
    document_name: str = Field(min_length=2, max_length=140)
    counterparty: str = Field(min_length=2, max_length=140)
    contract_type: Literal["MSA", "MoA", "AMC", "Mutual NDA", "SOW"] = "AMC"
    expires_label: str = "—"
    expires_on: date | None = None
    amc_value_inr: Decimal = Decimal("0.00")
    status: str = "Signed"


class FollowUpTaskIn(BaseModel):
    title: str | None = None
    assignee_name: str = "Meena Krishnan"
    priority: Literal["High", "Medium", "Low"] = "High"
    story_points: int = Field(default=2, ge=1, le=13)


class PortalMagicLinkIn(BaseModel):
    account_name: str = Field(min_length=2, max_length=140)
    expires_days: int = Field(default=14, ge=1, le=90)


class PortalUatSignoffIn(BaseModel):
    build_version: str = Field(default="3.2", max_length=32)
    accepted_by: str = Field(default="Client Stakeholder", min_length=2, max_length=120)
    milestone_id: str | None = None
    remarks: str = ""
