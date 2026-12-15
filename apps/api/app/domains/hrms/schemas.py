"""Module 5 Pydantic schemas for Directory KYC, VisionGate BSSID, Regularizations, Leaves, OKRs & Appraisals."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class VisionGateCheckinIn(BaseModel):
    user_id: str
    employee_name: str
    checkin_time: str
    source: str = "VISIONGATE"
    mode_detail: str = "Office · face + geofence verified"
    confidence: float = 0.99
    wifi_bssid: str | None = None
    geofence_ok: bool = True


class EmployeeKycUpdateIn(BaseModel):
    department: str | None = None
    phone: str | None = None
    emergency_contact: str | None = None
    bank_account_number: str | None = None
    ifsc_code: str | None = None
    pan_number: str | None = None
    aadhaar_number: str | None = None


class RegularizationCreateIn(BaseModel):
    work_date: date
    requested_time: str = Field(default="09:00", max_length=16)
    reason: str = Field(min_length=3, max_length=240)


class RegularizationDecisionIn(BaseModel):
    decision: Literal["Approved", "Rejected"]


class LeaveCreateIn(BaseModel):
    leave_type: str
    days: int = Field(ge=1, le=30, default=1)
    date_label: str
    project_team: str = "Core Engineering"


class HolidayCreateIn(BaseModel):
    holiday_date: date
    name: str = Field(min_length=2, max_length=120)
    region: str = "Tamil Nadu"
    is_optional: bool = False


class OkrProgressUpdateIn(BaseModel):
    progress_pct: int | None = Field(default=None, ge=0, le=100)
    key_results: list[dict] | None = None
    status: Literal["Green", "Amber", "Red"] | None = None


class AppraisalSubmitIn(BaseModel):
    employee_name: str = Field(min_length=2, max_length=120)
    period_label: str = "Q4 2026"
    self_rating: Decimal = Field(ge=1, le=5, default=Decimal("4.0"))
    self_notes: str = ""
    manager_rating: Decimal | None = Field(default=None, ge=0, le=5)
    manager_notes: str | None = None
    increment_pct: int | None = Field(default=None, ge=0, le=100)


class PolicyAckIn(BaseModel):
    policy_name: str = "NDA & IP Assignment"
    typed_signature: str = Field(min_length=2, max_length=120)


class MobileCheckinIn(BaseModel):
    checkin_time: str = Field(default="09:05", max_length=16)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    wifi_bssid: str | None = None
    biometric_verified: bool = True
    source: Literal["MOBILE_GEO", "VISIONGATE"] = "MOBILE_GEO"
    offline_recorded_at: str | None = None
