"""Module 3 Pydantic schemas for Projects, Sprint Tasks, CRs, RICE, Bugs, Time Logs & Releases."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class ProjectCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=140)
    project_type: Literal["CLIENT", "INTERNAL_PRODUCT"] = "CLIENT"
    client_name: str | None = None
    lead_name: str = "Karthik R"
    quoted_hours: Decimal = Field(gt=0, default=Decimal("200.00"))


class TaskStageIn(BaseModel):
    stage: str = Field(min_length=2, max_length=32)


class TaskUpdateIn(BaseModel):
    stage: str | None = None
    priority: str | None = None
    assignee_name: str | None = None
    story_points: int | None = Field(default=None, ge=1, le=21)
    pr_url: str | None = Field(default=None, max_length=240)
    task_type: Literal["Epic", "Story", "Task", "Bug"] | None = None


class TaskCreateIn(BaseModel):
    code: str | None = None
    title: str = Field(min_length=2, max_length=200)
    project_id: str | None = None
    stage: str = "Backlog"
    story_points: int = Field(ge=1, le=21, default=3)
    priority: str | None = None
    assignee_name: str | None = None
    task_type: Literal["Epic", "Story", "Task", "Bug"] = "Story"
    pr_url: str = ""


class TaskCommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=600)


class TimeLogIn(BaseModel):
    task_code: str = Field(min_length=1, max_length=24)
    project_id: str | None = None
    hours: Decimal = Field(gt=0, le=24)
    billable: bool = True
    notes: str = ""


class ChangeRequestIn(BaseModel):
    project_id: str
    description: str = Field(min_length=2, max_length=240)
    extra_cost: Decimal = Field(ge=0)


class ChangeRequestDecisionIn(BaseModel):
    decision: Literal["Approved", "Rejected"]


class RiceFeatureCreateIn(BaseModel):
    project_name: str = "VisionGate v2.4"
    feature_name: str = Field(min_length=2, max_length=160)
    reach: int = Field(ge=1, default=100)
    impact: Decimal = Field(gt=0, le=10, default=Decimal("2.0"))
    confidence: int = Field(ge=10, le=100, default=80)
    effort: Decimal = Field(gt=0, default=Decimal("2.0"))
    status: str = "Proposed"


class BugReportCreateIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    project_name: str = Field(min_length=1, max_length=140)
    severity: Literal["Critical", "High", "Medium", "Low"] = "Medium"
    owner_name: str = "Karthik R"


class BugStatusUpdateIn(BaseModel):
    status: Literal["Open", "In Progress", "Resolved", "Done"]


class ReleaseCreateIn(BaseModel):
    version: str = Field(min_length=2, max_length=40)
    project_name: str = "VisionGate v2.4"
    environment: str = "Staging"
    release_date: str = "Dec 11"
    uat_status: str = "Pending"
    status: str = "In Progress"
    rollback_plan: str = ""


class ReleaseSignoffIn(BaseModel):
    changelog_notes: str = Field(default="Production UAT signed off cleanly.", max_length=600)
