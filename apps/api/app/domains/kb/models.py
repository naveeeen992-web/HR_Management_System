"""Module 9: Knowledge Base, Wiki Revisions, SOPs, ADRs, MoMs & Brand Assets Models (`kb` schema)."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _uuid() -> str:
    return str(uuid4())


def _utcnow() -> datetime:
    return datetime.now(UTC)


class WikiPage(Base):
    """Versioned Markdown Wiki page (with PostgreSQL tsvector GIN search in prod)."""

    __tablename__ = "wiki_pages"
    __table_args__ = {"schema": "kb"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    section: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    version_num: Mapped[int] = mapped_column(Integer, default=1)
    meta_label: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    code_snippet: Mapped[str] = mapped_column(Text, default="")


class WikiRevision(Base):
    """Immutable historical snapshot of each WikiPage edit for diff viewing."""

    __tablename__ = "wiki_revisions"
    __table_args__ = {"schema": "kb"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    wiki_page_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("kb.wiki_pages.id", ondelete="CASCADE"), nullable=False
    )
    version_num: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    code_snippet: Mapped[str] = mapped_column(Text, default="")
    edited_by: Mapped[str] = mapped_column(String(100), default="Karthik Raja")
    change_summary: Mapped[str] = mapped_column(String(200), default="Updated page")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class SopItem(Base):
    """Department Standard Operating Procedure with per-user read confirmations."""

    __tablename__ = "sops"
    __table_args__ = {"schema": "kb"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    department: Mapped[str] = mapped_column(String(60), default="Engineering")
    department_steps: Mapped[str] = mapped_column(String(80), nullable=False)
    content_markdown: Mapped[str] = mapped_column(Text, default="")
    read_stats: Mapped[str] = mapped_column(String(40), nullable=False)
    read_confirmations: Mapped[list | None] = mapped_column(JSON, nullable=True)


class AdrRecord(Base):
    """Architecture Decision Record."""

    __tablename__ = "adrs"
    __table_args__ = {"schema": "kb"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="Proposed")
    date_label: Mapped[str] = mapped_column(String(32), nullable=False)
    author: Mapped[str] = mapped_column(String(80), nullable=False)
    context_md: Mapped[str] = mapped_column(Text, default="")
    decision_md: Mapped[str] = mapped_column(Text, default="")
    consequences_md: Mapped[str] = mapped_column(Text, default="")


class MeetingMinuteAction(Base):
    """Structured Meeting Minute & action item convertible into a Project sprint task."""

    __tablename__ = "meeting_minutes"
    __table_args__ = {"schema": "kb"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    meeting_title: Mapped[str] = mapped_column(String(140), nullable=False)
    attendees: Mapped[str] = mapped_column(String(240), default="Vikram, Karthik, Meena")
    agenda_notes: Mapped[str] = mapped_column(Text, default="")
    owner_name: Mapped[str] = mapped_column(String(100), default="Karthik R")
    action_text: Mapped[str] = mapped_column(String(240), nullable=False)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    converted_task_code: Mapped[str | None] = mapped_column(String(24), nullable=True)


class BrandAsset(Base):
    """Downloadable PeopleSync / Nuvam brand asset (SVG logo, palette JSON, templates)."""

    __tablename__ = "brand_assets"
    __table_args__ = {"schema": "kb"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    asset_name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(40), default="Logo")
    format_label: Mapped[str] = mapped_column(String(20), default="SVG")
    description: Mapped[str] = mapped_column(String(200), default="")
    hex_or_meta: Mapped[str] = mapped_column(String(80), default="")
    download_content: Mapped[str] = mapped_column(Text, default="")
    mime_type: Mapped[str] = mapped_column(String(80), default="image/svg+xml")
    file_size_label: Mapped[str] = mapped_column(String(24), default="4 KB")

