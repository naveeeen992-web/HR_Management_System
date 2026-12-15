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
    "ALTER TABLE internships.cohorts ADD COLUMN IF NOT EXISTS end_date DATE",
    "ALTER TABLE internships.applicants ADD COLUMN IF NOT EXISTS github_url VARCHAR(200) NOT NULL DEFAULT ''",
    "ALTER TABLE internships.applicants ADD COLUMN IF NOT EXISTS portfolio_url VARCHAR(200) NOT NULL DEFAULT ''",
    "ALTER TABLE internships.interns ADD COLUMN IF NOT EXISTS github_handle VARCHAR(80) NOT NULL DEFAULT ''",
    "ALTER TABLE internships.interns ADD COLUMN IF NOT EXISTS noc_uploaded BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE internships.interns ADD COLUMN IF NOT EXISTS noc_document_key VARCHAR(200) NOT NULL DEFAULT ''",
    "ALTER TABLE internships.interns ADD COLUMN IF NOT EXISTS offer_letter_signed BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE internships.interns ADD COLUMN IF NOT EXISTS nda_signed BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE internships.interns ADD COLUMN IF NOT EXISTS signed_at TIMESTAMPTZ",
    "ALTER TABLE internships.interns ADD COLUMN IF NOT EXISTS end_date DATE",
    "ALTER TABLE internships.mentor_reviews ADD COLUMN IF NOT EXISTS mentor_name VARCHAR(100) NOT NULL DEFAULT 'Karthik Raja'",
    "ALTER TABLE internships.mentor_reviews ADD COLUMN IF NOT EXISTS notes TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE internships.mentor_reviews ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ",
    "ALTER TABLE hrms.employee_profiles ADD COLUMN IF NOT EXISTS email VARCHAR(120) NOT NULL DEFAULT ''",
    "ALTER TABLE hrms.employee_profiles ADD COLUMN IF NOT EXISTS department VARCHAR(80) NOT NULL DEFAULT 'Engineering'",
    "ALTER TABLE hrms.employee_profiles ADD COLUMN IF NOT EXISTS phone VARCHAR(32) NOT NULL DEFAULT ''",
    "ALTER TABLE hrms.employee_profiles ADD COLUMN IF NOT EXISTS emergency_contact VARCHAR(120) NOT NULL DEFAULT ''",
    "ALTER TABLE hrms.employee_profiles ADD COLUMN IF NOT EXISTS bank_account_masked VARCHAR(40) NOT NULL DEFAULT 'XXXXXX4821'",
    "ALTER TABLE hrms.employee_profiles ADD COLUMN IF NOT EXISTS ifsc_code VARCHAR(20) NOT NULL DEFAULT 'HDFC0000123'",
    "ALTER TABLE hrms.employee_profiles ADD COLUMN IF NOT EXISTS pan_encrypted TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE hrms.employee_profiles ADD COLUMN IF NOT EXISTS aadhaar_encrypted TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE hrms.employee_profiles ADD COLUMN IF NOT EXISTS pan_masked VARCHAR(24) NOT NULL DEFAULT ''",
    "ALTER TABLE hrms.employee_profiles ADD COLUMN IF NOT EXISTS aadhaar_masked VARCHAR(24) NOT NULL DEFAULT ''",
    "ALTER TABLE hrms.employee_profiles ADD COLUMN IF NOT EXISTS compensation_history JSON",
    "ALTER TABLE hrms.employee_profiles ADD COLUMN IF NOT EXISTS joined_date VARCHAR(32) NOT NULL DEFAULT 'Jan 2025'",
    "ALTER TABLE hrms.leave_requests ADD COLUMN IF NOT EXISTS project_team VARCHAR(80) NOT NULL DEFAULT 'Core Engineering'",
    "ALTER TABLE hrms.leave_requests ADD COLUMN IF NOT EXISTS overlap_warning BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE hrms.okrs ADD COLUMN IF NOT EXISTS owner_name VARCHAR(100) NOT NULL DEFAULT 'Vikram Nair'",
    "ALTER TABLE hrms.okrs ADD COLUMN IF NOT EXISTS quarter VARCHAR(24) NOT NULL DEFAULT 'Q4 2026'",
    "ALTER TABLE hrms.okrs ADD COLUMN IF NOT EXISTS key_results JSON",
    "ALTER TABLE crm.deals ADD COLUMN IF NOT EXISTS probability_pct INTEGER NOT NULL DEFAULT 20",
    "ALTER TABLE crm.deals ADD COLUMN IF NOT EXISTS source VARCHAR(32) NOT NULL DEFAULT 'Outbound'",
    "ALTER TABLE crm.deals ADD COLUMN IF NOT EXISTS last_activity_at TIMESTAMPTZ",
    "ALTER TABLE crm.quotations ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 1",
    "ALTER TABLE crm.quotations ADD COLUMN IF NOT EXISTS supply_type VARCHAR(16) NOT NULL DEFAULT 'INTRA'",
    "ALTER TABLE crm.quotations ADD COLUMN IF NOT EXISTS gst_amount NUMERIC(14, 2) NOT NULL DEFAULT 0.00",
    "ALTER TABLE crm.quotations ADD COLUMN IF NOT EXISTS total_amount NUMERIC(14, 2) NOT NULL DEFAULT 0.00",
    "ALTER TABLE crm.quotations ADD COLUMN IF NOT EXISTS valid_until VARCHAR(32) NOT NULL DEFAULT '30 days'",
    "ALTER TABLE crm.quotations ADD COLUMN IF NOT EXISTS notes TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE crm.contracts ADD COLUMN IF NOT EXISTS expires_on DATE",
    "ALTER TABLE crm.contracts ADD COLUMN IF NOT EXISTS amc_value_inr NUMERIC(14, 2) NOT NULL DEFAULT 0.00",
    "ALTER TABLE crm.contracts ADD COLUMN IF NOT EXISTS auto_renew_alert BOOLEAN NOT NULL DEFAULT TRUE",
    "ALTER TABLE crm.interaction_logs ADD COLUMN IF NOT EXISTS follow_up_task_id VARCHAR(40)",
    "ALTER TABLE compliance.grants ADD COLUMN IF NOT EXISTS scheme_code VARCHAR(60) NOT NULL DEFAULT 'EDII-TN'",
    "ALTER TABLE compliance.grants ADD COLUMN IF NOT EXISTS company_match_pct INTEGER NOT NULL DEFAULT 20",
    "ALTER TABLE compliance.grants ADD COLUMN IF NOT EXISTS knowledge_partner_id VARCHAR(36)",
    "ALTER TABLE compliance.grant_tranches ADD COLUMN IF NOT EXISTS dispatched_label VARCHAR(32) NOT NULL DEFAULT '—'",
    "ALTER TABLE compliance.grant_tranches ADD COLUMN IF NOT EXISTS uc_uploaded BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE compliance.grant_tranches ADD COLUMN IF NOT EXISTS soe_uploaded BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE compliance.grant_tranches ADD COLUMN IF NOT EXISTS audit_report_uploaded BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE compliance.grant_tranches ADD COLUMN IF NOT EXISTS submitted_at TIMESTAMPTZ",
    "ALTER TABLE compliance.knowledge_partners ADD COLUMN IF NOT EXISTS bank_account_masked VARCHAR(40) NOT NULL DEFAULT ''",
    "ALTER TABLE compliance.knowledge_partners ADD COLUMN IF NOT EXISTS ifsc_code VARCHAR(20) NOT NULL DEFAULT ''",
    "ALTER TABLE compliance.knowledge_partners ADD COLUMN IF NOT EXISTS cancelled_cheque_key VARCHAR(160) NOT NULL DEFAULT ''",
    "ALTER TABLE compliance.knowledge_partners ADD COLUMN IF NOT EXISTS cancelled_cheque_verified BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE compliance.compliance_obligations ADD COLUMN IF NOT EXISTS category VARCHAR(24) NOT NULL DEFAULT 'ROC'",
    "ALTER TABLE compliance.compliance_obligations ADD COLUMN IF NOT EXISTS month_num INTEGER NOT NULL DEFAULT 12",
    "ALTER TABLE compliance.compliance_obligations ADD COLUMN IF NOT EXISTS due_day INTEGER NOT NULL DEFAULT 20",
    "ALTER TABLE infra.servers_gpu_nodes ADD COLUMN IF NOT EXISTS cpu_temp_c INTEGER NOT NULL DEFAULT 48",
    "ALTER TABLE infra.servers_gpu_nodes ADD COLUMN IF NOT EXISTS last_heartbeat_at TIMESTAMPTZ",
    "ALTER TABLE infra.cloud_resources ADD COLUMN IF NOT EXISTS sync_source VARCHAR(40) NOT NULL DEFAULT 'API'",
    "ALTER TABLE infra.cloud_resources ADD COLUMN IF NOT EXISTS last_synced_at TIMESTAMPTZ",
    "ALTER TABLE infra.secrets_metadata ADD COLUMN IF NOT EXISTS last_rotated_on DATE",
    "ALTER TABLE infra.secrets_metadata ADD COLUMN IF NOT EXISTS rotation_interval_days INTEGER NOT NULL DEFAULT 90",
    "ALTER TABLE infra.incidents ADD COLUMN IF NOT EXISTS severity VARCHAR(24) NOT NULL DEFAULT 'Medium'",
    "ALTER TABLE infra.incidents ADD COLUMN IF NOT EXISTS timeline_notes TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE infra.incidents ADD COLUMN IF NOT EXISTS action_items TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE kb.wiki_pages ADD COLUMN IF NOT EXISTS version_num INTEGER NOT NULL DEFAULT 1",
    "ALTER TABLE kb.wiki_pages ADD COLUMN IF NOT EXISTS search_tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', coalesce(title,'') || ' ' || coalesce(section,'') || ' ' || coalesce(body,'') || ' ' || coalesce(code_snippet,''))) STORED",
    "CREATE INDEX IF NOT EXISTS ix_kb_wiki_pages_search_tsv ON kb.wiki_pages USING GIN (search_tsv)",
    "ALTER TABLE kb.sops ADD COLUMN IF NOT EXISTS department VARCHAR(60) NOT NULL DEFAULT 'Engineering'",
    "ALTER TABLE kb.sops ADD COLUMN IF NOT EXISTS content_markdown TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE kb.sops ADD COLUMN IF NOT EXISTS read_confirmations JSON",
    "ALTER TABLE kb.adrs ADD COLUMN IF NOT EXISTS context_md TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE kb.adrs ADD COLUMN IF NOT EXISTS decision_md TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE kb.adrs ADD COLUMN IF NOT EXISTS consequences_md TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE kb.meeting_minutes ADD COLUMN IF NOT EXISTS attendees VARCHAR(240) NOT NULL DEFAULT 'Vikram, Karthik, Meena'",
    "ALTER TABLE kb.meeting_minutes ADD COLUMN IF NOT EXISTS agenda_notes TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE kb.meeting_minutes ADD COLUMN IF NOT EXISTS owner_name VARCHAR(100) NOT NULL DEFAULT 'Karthik R'",
    "ALTER TABLE core_iam.roles ADD COLUMN IF NOT EXISTS description VARCHAR(200) NOT NULL DEFAULT ''",
    "ALTER TABLE core_iam.roles ADD COLUMN IF NOT EXISTS is_system BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE core_iam.roles ADD COLUMN IF NOT EXISTS created_by VARCHAR(120) NOT NULL DEFAULT 'System'",
    "ALTER TABLE core_iam.users ALTER COLUMN mfa_secret TYPE VARCHAR(255)",
    "ALTER TABLE core_iam.users ADD COLUMN IF NOT EXISTS must_reset_password BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE core_iam.users ADD COLUMN IF NOT EXISTS invited_by VARCHAR(120)",
    "ALTER TABLE core_iam.user_sessions ADD COLUMN IF NOT EXISTS user_agent VARCHAR(200) NOT NULL DEFAULT 'PeopleSync Web'",
    "ALTER TABLE core_iam.user_sessions ADD COLUMN IF NOT EXISTS last_seen_at TIMESTAMPTZ",
)

PG_RLS_AND_PARTITIONING_STATEMENTS = (
    """
    CREATE OR REPLACE FUNCTION audit.ensure_monthly_partition(target_ts timestamptz)
    RETURNS void LANGUAGE plpgsql AS $$
    DECLARE
        m_start date := date_trunc('month', target_ts)::date;
        m_end date := (date_trunc('month', target_ts) + interval '1 month')::date;
        part_name text := format('audit_logs_%s', to_char(m_start, 'YYYY_MM'));
        is_part char(1);
    BEGIN
        SELECT c.relkind INTO is_part
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'audit' AND c.relname = 'audit_logs';
        IF is_part = 'p' THEN
            EXECUTE format(
                'CREATE TABLE IF NOT EXISTS audit.%I PARTITION OF audit.audit_logs FOR VALUES FROM (%L) TO (%L)',
                part_name, m_start::timestamptz, m_end::timestamptz
            );
        END IF;
    END;
    $$;
    """,
    """
    DO $$
    DECLARE rel_kind char(1);
    BEGIN
        SELECT c.relkind INTO rel_kind
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'audit' AND c.relname = 'audit_logs';
        IF rel_kind = 'r' THEN
            ALTER TABLE audit.audit_logs RENAME TO audit_logs_legacy;
            CREATE TABLE audit.audit_logs (
                id varchar(36) NOT NULL,
                timestamp timestamptz NOT NULL DEFAULT now(),
                actor_id varchar(36) NOT NULL,
                actor_name varchar(120) NOT NULL,
                ip_address varchar(64) NOT NULL DEFAULT '127.0.0.1',
                module varchar(60) NOT NULL,
                action varchar(80) NOT NULL,
                entity_type varchar(60) NOT NULL,
                entity_id varchar(80) NOT NULL,
                old_values json,
                new_values json,
                PRIMARY KEY (id, timestamp)
            ) PARTITION BY RANGE (timestamp);
            CREATE INDEX IF NOT EXISTS ix_audit_logs_part_ts ON audit.audit_logs (timestamp);
            CREATE TABLE IF NOT EXISTS audit.audit_logs_default PARTITION OF audit.audit_logs DEFAULT;
            PERFORM audit.ensure_monthly_partition('2026-11-01T00:00:00Z'::timestamptz);
            PERFORM audit.ensure_monthly_partition('2026-12-01T00:00:00Z'::timestamptz);
            PERFORM audit.ensure_monthly_partition('2027-01-01T00:00:00Z'::timestamptz);
            PERFORM audit.ensure_monthly_partition(now());
            INSERT INTO audit.audit_logs (id, timestamp, actor_id, actor_name, ip_address, module, action, entity_type, entity_id, old_values, new_values)
            SELECT id, COALESCE(timestamp, now()), actor_id, actor_name, ip_address, module, action, entity_type, entity_id, old_values, new_values
            FROM audit.audit_logs_legacy;
            DROP TABLE audit.audit_logs_legacy;
        ELSIF rel_kind = 'p' THEN
            CREATE TABLE IF NOT EXISTS audit.audit_logs_default PARTITION OF audit.audit_logs DEFAULT;
            PERFORM audit.ensure_monthly_partition('2026-12-01T00:00:00Z'::timestamptz);
            PERFORM audit.ensure_monthly_partition(now());
        END IF;
    END;
    $$;
    """,
    """
    DO $$
    BEGIN
        ALTER TABLE finance.payslips ENABLE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS rls_payslips_isolation ON finance.payslips;
        CREATE POLICY rls_payslips_isolation ON finance.payslips USING (
            COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')
            OR recipient_name = current_setting('app.user_name', true)
        );
        ALTER TABLE finance.expenses ENABLE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS rls_expenses_isolation ON finance.expenses;
        CREATE POLICY rls_expenses_isolation ON finance.expenses USING (
            COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')
            OR submitted_by = current_setting('app.user_name', true)
        );
        ALTER TABLE hrms.employee_profiles ENABLE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS rls_employee_profiles_isolation ON hrms.employee_profiles;
        CREATE POLICY rls_employee_profiles_isolation ON hrms.employee_profiles USING (
            COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')
            OR user_id = current_setting('app.user_id', true)
            OR full_name = current_setting('app.user_name', true)
        );
        ALTER TABLE hrms.attendance_logs ENABLE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS rls_attendance_logs_isolation ON hrms.attendance_logs;
        CREATE POLICY rls_attendance_logs_isolation ON hrms.attendance_logs USING (
            COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')
            OR user_id = current_setting('app.user_id', true)
            OR employee_name = current_setting('app.user_name', true)
        );
        ALTER TABLE hrms.leave_requests ENABLE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS rls_leave_requests_isolation ON hrms.leave_requests;
        CREATE POLICY rls_leave_requests_isolation ON hrms.leave_requests USING (
            COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')
            OR employee_name = current_setting('app.user_name', true)
        );
        ALTER TABLE internships.interns ENABLE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS rls_interns_isolation ON internships.interns;
        CREATE POLICY rls_interns_isolation ON internships.interns USING (
            COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')
            OR full_name = current_setting('app.user_name', true)
        );
    END;
    $$;
    """,
)


async def init_db(target_engine: AsyncEngine | None = None) -> None:
    """Create schemas (on PostgreSQL), tables, additive columns, RLS, and monthly audit partitions."""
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
            for pg_stmt in PG_RLS_AND_PARTITIONING_STATEMENTS:
                await conn.execute(text(pg_stmt))


async def get_db() -> AsyncIterator[AsyncSession]:
    """Yield an async database session per request."""
    async with SessionLocal() as session:
        yield session
