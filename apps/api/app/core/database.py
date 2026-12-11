"""Async SQLAlchemy 2.0 database engine, session factory, and multi-schema base."""

import importlib.util
import sys
from collections.abc import AsyncIterator

from sqlalchemy import MetaData, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

ALL_SCHEMAS = (
    "core_iam",
    "finance",
    "projects",
    "internships",
    "hrms",
    "crm",
    "compliance",
    "infra",
    "kb",
    "audit",
)

SQLITE_SCHEMA_MAP: dict[str, str | None] = {schema: None for schema in ALL_SCHEMAS}

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Declarative base shared across all 10 NuvamOS domain schemas."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def _ensure_aiosqlite_available() -> None:
    if importlib.util.find_spec("aiosqlite") is None and "aiosqlite" not in sys.modules:
        from app.core import sqlite_shim

        sys.modules["aiosqlite"] = sqlite_shim


def build_engine(database_url: str | None = None) -> AsyncEngine:
    """Create an async engine configured for PostgreSQL 16 or SQLite dev/test."""
    url = database_url or get_settings().database_url
    is_sqlite = url.startswith("sqlite")
    if is_sqlite:
        _ensure_aiosqlite_available()
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    exec_opts = {"schema_translate_map": SQLITE_SCHEMA_MAP} if is_sqlite else {}
    return create_async_engine(
        url,
        echo=False,
        future=True,
        connect_args=connect_args,
        execution_options=exec_opts,
    )


engine = build_engine()
SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)


ADDITIVE_PG_MIGRATIONS = (
    "ALTER TABLE finance.expenses ADD COLUMN IF NOT EXISTS vendor_gstin VARCHAR(20) NOT NULL DEFAULT ''",
    "ALTER TABLE finance.expenses ADD COLUMN IF NOT EXISTS input_gst_amount NUMERIC(14, 2) NOT NULL DEFAULT 0.00",
    "ALTER TABLE finance.expenses ADD COLUMN IF NOT EXISTS has_tax_invoice BOOLEAN NOT NULL DEFAULT TRUE",
    "ALTER TABLE finance.expenses ADD COLUMN IF NOT EXISTS receipt_key VARCHAR(200) NOT NULL DEFAULT ''",
    "ALTER TABLE finance.expenses ADD COLUMN IF NOT EXISTS project_id VARCHAR(36)",
    "ALTER TABLE finance.expenses ADD COLUMN IF NOT EXISTS payout_status VARCHAR(24) NOT NULL DEFAULT 'Unqueued'",
    "ALTER TABLE finance.payslips ADD COLUMN IF NOT EXISTS lop_days INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE finance.payslips ADD COLUMN IF NOT EXISTS gross_pay NUMERIC(14, 2) NOT NULL DEFAULT 0.00",
    "ALTER TABLE finance.payslips ADD COLUMN IF NOT EXISTS pf_deduction NUMERIC(14, 2) NOT NULL DEFAULT 0.00",
    "ALTER TABLE finance.payslips ADD COLUMN IF NOT EXISTS pt_deduction NUMERIC(14, 2) NOT NULL DEFAULT 0.00",
    "ALTER TABLE finance.payslips ADD COLUMN IF NOT EXISTS tds_deduction NUMERIC(14, 2) NOT NULL DEFAULT 0.00",
    "ALTER TABLE projects.tasks ADD COLUMN IF NOT EXISTS task_type VARCHAR(16) NOT NULL DEFAULT 'Story'",
    "ALTER TABLE projects.tasks ADD COLUMN IF NOT EXISTS pr_url VARCHAR(240) NOT NULL DEFAULT ''",
    "ALTER TABLE projects.tasks ADD COLUMN IF NOT EXISTS due_label VARCHAR(32) NOT NULL DEFAULT ''",
    "ALTER TABLE projects.releases ADD COLUMN IF NOT EXISTS project_name VARCHAR(140) NOT NULL DEFAULT 'VisionGate v2.4'",
    "ALTER TABLE projects.releases ADD COLUMN IF NOT EXISTS changelog_notes TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE projects.releases ADD COLUMN IF NOT EXISTS rollback_plan TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE projects.releases ADD COLUMN IF NOT EXISTS signed_off_at TIMESTAMPTZ",
)


async def init_db(target_engine: AsyncEngine | None = None) -> None:
    """Create schemas (on PostgreSQL), tables, and idempotent additive columns."""
    import app.domains.models_registry  # noqa: F401

    eng = target_engine or engine
    is_sqlite = str(eng.url).startswith("sqlite")
    async with eng.begin() as conn:
        if not is_sqlite:
            for schema in ALL_SCHEMAS:
                await conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema}"))
        await conn.run_sync(Base.metadata.create_all)
        if not is_sqlite:
            for ddl in ADDITIVE_PG_MIGRATIONS:
                await conn.execute(text(ddl))


async def get_db() -> AsyncIterator[AsyncSession]:
    """Yield an async database session per request."""
    async with SessionLocal() as session:
        yield session
