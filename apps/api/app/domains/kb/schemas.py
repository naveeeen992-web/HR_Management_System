"""Module 9 Pydantic schemas for Wiki Pages, Revisions, SOPs, ADRs, Structured MoMs & Brand Assets."""

from typing import Literal

from pydantic import BaseModel, Field


class WikiCreateIn(BaseModel):
    slug: str = Field(min_length=2, max_length=80)
    section: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=2, max_length=140)
    body: str = Field(min_length=1)
    code_snippet: str = ""
    change_summary: str = "Initial draft"


class WikiUpdateIn(BaseModel):
    section: str | None = Field(default=None, max_length=80)
    title: str | None = Field(default=None, max_length=140)
    body: str | None = None
    code_snippet: str | None = None
    change_summary: str = "Updated page"


class SopCreateIn(BaseModel):
    title: str = Field(min_length=2, max_length=140)
    department: str = Field(default="Engineering", max_length=60)
    department_steps: str = Field(min_length=2, max_length=80)
    content_markdown: str = ""


class SopUpdateIn(BaseModel):
    title: str | None = Field(default=None, max_length=140)
    department: str | None = Field(default=None, max_length=60)
    department_steps: str | None = Field(default=None, max_length=80)
    content_markdown: str | None = None


class AdrCreateIn(BaseModel):
    code: str = Field(min_length=3, max_length=24)
    title: str = Field(min_length=3, max_length=200)
    status: Literal["Proposed", "Accepted", "Deprecated", "Superseded"] = "Proposed"
    date_label: str = "Dec 12"
    author: str = "Karthik R"
    context_md: str = ""
    decision_md: str = ""
    consequences_md: str = ""


class AdrUpdateIn(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    status: Literal["Proposed", "Accepted", "Deprecated", "Superseded"] | None = None
    date_label: str | None = None
    context_md: str | None = None
    decision_md: str | None = None
    consequences_md: str | None = None


class MomActionItemIn(BaseModel):
    action_text: str = Field(min_length=2, max_length=240)
    owner_name: str = "Karthik R"
    done: bool = False


class MomCreateIn(BaseModel):
    meeting_title: str = Field(min_length=2, max_length=140)
    attendees: str = "Vikram, Karthik, Meena"
    agenda_notes: str = ""
    actions: list[MomActionItemIn] = []
    action_text: str | None = None
    owner_name: str = "Karthik R"


class MomUpdateIn(BaseModel):
    meeting_title: str | None = None
    attendees: str | None = None
    agenda_notes: str | None = None
    owner_name: str | None = None
    action_text: str | None = None
    done: bool | None = None


class BrandAssetCreateIn(BaseModel):
    asset_name: str = Field(min_length=2, max_length=120)
    category: str = "Template"
    format_label: str = "SVG"
    description: str = ""
    hex_or_meta: str = ""
    download_content: str = ""
    mime_type: str = "text/plain"
