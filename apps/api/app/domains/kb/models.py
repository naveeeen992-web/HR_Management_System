"""Module 9: Knowledge Base, SOPs, ADRs, MoMs & Brand Kit Models (`kb` schema)."""

from uuid import uuid4

from sqlalchemy import Boolean, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _uuid() -> str:
    return str(uuid4())


class WikiPage(Base):
    """Versioned Markdown Wiki page."""

    __tablename__ = "wiki_pages"
    __table_args__ = {"schema": "kb"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    section: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    meta_label: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    code_snippet: Mapped[str] = mapped_column(Text, default="")


class SopItem(Base):
    """Department Standard Operating Procedure."""

    __tablename__ = "sops"
    __table_args__ = {"schema": "kb"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    department_steps: Mapped[str] = mapped_column(String(80), nullable=False)
    read_stats: Mapped[str] = mapped_column(String(40), nullable=False)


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


class MeetingMinuteAction(Base):
    """Meeting minute action item convertible into a Project sprint task."""

    __tablename__ = "meeting_minutes"
    __table_args__ = {"schema": "kb"}

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    meeting_title: Mapped[str] = mapped_column(String(140), nullable=False)
    action_text: Mapped[str] = mapped_column(String(240), nullable=False)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    converted_task_code: Mapped[str | None] = mapped_column(String(24), nullable=True)

