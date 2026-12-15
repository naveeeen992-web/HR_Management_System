"""Module 4 Pydantic schemas for ATS Scorecards, Onboarding/E-Sign, Reviews & Standups."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class StandupIn(BaseModel):
    summary: str = Field(min_length=2, max_length=500)


class ApplicantStageIn(BaseModel):
    stage: str = Field(min_length=2, max_length=32)


class ApplicantCreateIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    college_track: str = Field(min_length=2, max_length=120)
    cohort_code: str = "W26"
    github_url: str = ""
    portfolio_url: str = ""


class ScorecardCreateIn(BaseModel):
    technical_score: int = Field(ge=1, le=5)
    problem_solving_score: int = Field(ge=1, le=5)
    communication_score: int = Field(ge=1, le=5)
    recommendation: Literal["Strong Hire", "Hire", "Hold", "No Hire"] = "Hire"
    notes: str = ""


class ConvertApplicantIn(BaseModel):
    track: str = "Full-Stack"
    mentor_name: str = "Karthik R"
    duration_label: str = "3 mo"
    monthly_stipend: Decimal = Field(ge=0, default=Decimal("8000.00"))
    github_handle: str = ""
    noc_uploaded: bool = False
    offer_letter_signed: bool = False
    nda_signed: bool = False


class InternOnboardingIn(BaseModel):
    github_handle: str = Field(min_length=2, max_length=80)
    noc_uploaded: bool = True
    noc_document_key: str = ""


class InternEsignIn(BaseModel):
    offer_letter_signed: bool = True
    nda_signed: bool = True


class MentorReviewCreateIn(BaseModel):
    intern_name: str = Field(min_length=2, max_length=120)
    code_quality: int = Field(ge=1, le=5)
    punctuality: int = Field(ge=1, le=5)
    problem_solving: int = Field(ge=1, le=5)
    ownership: int = Field(ge=1, le=5)
    notes: str = ""
