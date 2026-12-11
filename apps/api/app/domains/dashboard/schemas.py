"""Module 1 Pydantic schemas for Command Center, Escalations & Unified Approvals."""

from typing import Literal

from pydantic import BaseModel, Field

DateRangeFilter = Literal["MTD", "QTD", "YTD"]


class ApprovalDecisionIn(BaseModel):
    """Decision payload for an item in the unified approvals queue."""

    decision: str = Field(pattern="^(Approved|Rejected)$")


class ApprovalCommentIn(BaseModel):
    """Reviewer note attached to a unified approval record."""

    comment: str = Field(min_length=1, max_length=500)


class EscalationCreateIn(BaseModel):
    """1-click escalation payload dispatched from Delivery Pulse into Project workflows."""

    entity_type: Literal["milestone", "project", "task"] = "milestone"
    entity_title: str = Field(min_length=2, max_length=200)
    project_name: str = Field(min_length=1, max_length=140)
    note: str = Field(min_length=2, max_length=500)
    severity: Literal["Amber", "Red"] = "Red"
