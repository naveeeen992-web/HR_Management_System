"""initial_10_schemas: Full 10-schema PeopleSync schema, GIN index, RLS policies, and monthly audit partitioning.

Revision ID: 0001_initial_10_schemas
Revises: 
Create Date: 2026-12-12 23:55:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_10_schemas"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ALL_SCHEMAS = ('core_iam', 'finance', 'projects', 'internships', 'hrms', 'crm', 'compliance', 'infra', 'kb', 'audit')
PG_RLS_AND_PARTITIONING_STATEMENTS = ("\n    CREATE OR REPLACE FUNCTION audit.ensure_monthly_partition(target_ts timestamptz)\n    RETURNS void LANGUAGE plpgsql AS $$\n    DECLARE\n        m_start date := date_trunc('month', target_ts)::date;\n        m_end date := (date_trunc('month', target_ts) + interval '1 month')::date;\n        part_name text := format('audit_logs_%s', to_char(m_start, 'YYYY_MM'));\n        is_part char(1);\n    BEGIN\n        SELECT c.relkind INTO is_part\n        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace\n        WHERE n.nspname = 'audit' AND c.relname = 'audit_logs';\n        IF is_part = 'p' THEN\n            EXECUTE format(\n                'CREATE TABLE IF NOT EXISTS audit.%I PARTITION OF audit.audit_logs FOR VALUES FROM (%L) TO (%L)',\n                part_name, m_start::timestamptz, m_end::timestamptz\n            );\n        END IF;\n    END;\n    $$;\n    ", "\n    DO $$\n    DECLARE rel_kind char(1);\n    BEGIN\n        SELECT c.relkind INTO rel_kind\n        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace\n        WHERE n.nspname = 'audit' AND c.relname = 'audit_logs';\n        IF rel_kind = 'r' THEN\n            ALTER TABLE audit.audit_logs RENAME TO audit_logs_legacy;\n            CREATE TABLE audit.audit_logs (\n                id varchar(36) NOT NULL,\n                timestamp timestamptz NOT NULL DEFAULT now(),\n                actor_id varchar(36) NOT NULL,\n                actor_name varchar(120) NOT NULL,\n                ip_address varchar(64) NOT NULL DEFAULT '127.0.0.1',\n                module varchar(60) NOT NULL,\n                action varchar(80) NOT NULL,\n                entity_type varchar(60) NOT NULL,\n                entity_id varchar(80) NOT NULL,\n                old_values json,\n                new_values json,\n                PRIMARY KEY (id, timestamp)\n            ) PARTITION BY RANGE (timestamp);\n            CREATE INDEX IF NOT EXISTS ix_audit_logs_part_ts ON audit.audit_logs (timestamp);\n            CREATE TABLE IF NOT EXISTS audit.audit_logs_default PARTITION OF audit.audit_logs DEFAULT;\n            PERFORM audit.ensure_monthly_partition('2026-11-01T00:00:00Z'::timestamptz);\n            PERFORM audit.ensure_monthly_partition('2026-12-01T00:00:00Z'::timestamptz);\n            PERFORM audit.ensure_monthly_partition('2027-01-01T00:00:00Z'::timestamptz);\n            PERFORM audit.ensure_monthly_partition(now());\n            INSERT INTO audit.audit_logs (id, timestamp, actor_id, actor_name, ip_address, module, action, entity_type, entity_id, old_values, new_values)\n            SELECT id, COALESCE(timestamp, now()), actor_id, actor_name, ip_address, module, action, entity_type, entity_id, old_values, new_values\n            FROM audit.audit_logs_legacy;\n            DROP TABLE audit.audit_logs_legacy;\n        ELSIF rel_kind = 'p' THEN\n            CREATE TABLE IF NOT EXISTS audit.audit_logs_default PARTITION OF audit.audit_logs DEFAULT;\n            PERFORM audit.ensure_monthly_partition('2026-12-01T00:00:00Z'::timestamptz);\n            PERFORM audit.ensure_monthly_partition(now());\n        END IF;\n    END;\n    $$;\n    ", "\n    DO $$\n    BEGIN\n        ALTER TABLE finance.payslips ENABLE ROW LEVEL SECURITY;\n        DROP POLICY IF EXISTS rls_payslips_isolation ON finance.payslips;\n        CREATE POLICY rls_payslips_isolation ON finance.payslips USING (\n            COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')\n            OR recipient_name = current_setting('app.user_name', true)\n        );\n        ALTER TABLE finance.expenses ENABLE ROW LEVEL SECURITY;\n        DROP POLICY IF EXISTS rls_expenses_isolation ON finance.expenses;\n        CREATE POLICY rls_expenses_isolation ON finance.expenses USING (\n            COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')\n            OR submitted_by = current_setting('app.user_name', true)\n        );\n        ALTER TABLE hrms.employee_profiles ENABLE ROW LEVEL SECURITY;\n        DROP POLICY IF EXISTS rls_employee_profiles_isolation ON hrms.employee_profiles;\n        CREATE POLICY rls_employee_profiles_isolation ON hrms.employee_profiles USING (\n            COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')\n            OR user_id = current_setting('app.user_id', true)\n            OR full_name = current_setting('app.user_name', true)\n        );\n        ALTER TABLE hrms.attendance_logs ENABLE ROW LEVEL SECURITY;\n        DROP POLICY IF EXISTS rls_attendance_logs_isolation ON hrms.attendance_logs;\n        CREATE POLICY rls_attendance_logs_isolation ON hrms.attendance_logs USING (\n            COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')\n            OR user_id = current_setting('app.user_id', true)\n            OR employee_name = current_setting('app.user_name', true)\n        );\n        ALTER TABLE hrms.leave_requests ENABLE ROW LEVEL SECURITY;\n        DROP POLICY IF EXISTS rls_leave_requests_isolation ON hrms.leave_requests;\n        CREATE POLICY rls_leave_requests_isolation ON hrms.leave_requests USING (\n            COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')\n            OR employee_name = current_setting('app.user_name', true)\n        );\n        ALTER TABLE internships.interns ENABLE ROW LEVEL SECURITY;\n        DROP POLICY IF EXISTS rls_interns_isolation ON internships.interns;\n        CREATE POLICY rls_interns_isolation ON internships.interns USING (\n            COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')\n            OR full_name = current_setting('app.user_name', true)\n        );\n    END;\n    $$;\n    ")


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    if is_pg:
        for sch in ALL_SCHEMAS:
            op.execute(sa.text(f"CREATE SCHEMA IF NOT EXISTS {sch}"))

    op.create_table(
        'audit_logs',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('timestamp', sa.DateTime(timezone=True), nullable=False),
        sa.Column('actor_id', sa.String(length=36), nullable=False),
        sa.Column('actor_name', sa.String(length=120), nullable=False),
        sa.Column('ip_address', sa.String(length=64), nullable=False),
        sa.Column('module', sa.String(length=60), nullable=False),
        sa.Column('action', sa.String(length=80), nullable=False),
        sa.Column('entity_type', sa.String(length=60), nullable=False),
        sa.Column('entity_id', sa.String(length=80), nullable=False),
        sa.Column('old_values', sa.JSON(), nullable=True),
        sa.Column('new_values', sa.JSON(), nullable=True),
        schema='audit',
    )
    op.create_index('ix_audit_logs_timestamp', 'audit_logs', ['timestamp'], unique=False, schema='audit')
    op.create_table(
        'notification_queue',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('category', sa.String(length=40), nullable=False),
        sa.Column('module_id', sa.Integer(), nullable=False),
        sa.Column('tab_index', sa.Integer(), nullable=False),
        sa.Column('is_read', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        schema='audit',
    )
    op.create_table(
        'webhook_deliveries',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('provider', sa.String(length=60), nullable=False),
        sa.Column('event_name', sa.String(length=80), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.Column('payload_summary', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        schema='audit',
    )
    op.create_table(
        'compliance_obligations',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('form_name', sa.String(length=80), nullable=False),
        sa.Column('period', sa.String(length=40), nullable=False),
        sa.Column('category', sa.String(length=24), nullable=False),
        sa.Column('owner', sa.String(length=60), nullable=False),
        sa.Column('due_label', sa.String(length=40), nullable=False),
        sa.Column('month_num', sa.Integer(), nullable=False),
        sa.Column('due_day', sa.Integer(), nullable=False),
        sa.Column('window_label', sa.String(length=40), nullable=False),
        sa.Column('srn_arn', sa.String(length=60), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='compliance',
    )
    op.create_table(
        'grant_tranches',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('grant_name', sa.String(length=140), nullable=False),
        sa.Column('tranche_label', sa.String(length=120), nullable=False),
        sa.Column('progress_pct', sa.Integer(), nullable=False),
        sa.Column('tracking_id', sa.String(length=60), nullable=False),
        sa.Column('dispatched_label', sa.String(length=32), nullable=False),
        sa.Column('uc_uploaded', sa.Boolean(), nullable=False),
        sa.Column('soe_uploaded', sa.Boolean(), nullable=False),
        sa.Column('audit_report_uploaded', sa.Boolean(), nullable=False),
        sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='compliance',
    )
    op.create_table(
        'grants',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('name', sa.String(length=140), nullable=False),
        sa.Column('scheme_code', sa.String(length=60), nullable=False),
        sa.Column('sanctioned_amount', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('received_amount', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('company_match_pct', sa.Integer(), nullable=False),
        sa.Column('knowledge_partner_id', sa.String(length=36), nullable=True),
        sa.Column('status_detail', sa.String(length=80), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='compliance',
    )
    op.create_table(
        'knowledge_partners',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('partner_name', sa.String(length=140), nullable=False),
        sa.Column('partner_type', sa.String(length=40), nullable=False),
        sa.Column('contact_person', sa.String(length=120), nullable=False),
        sa.Column('validity', sa.String(length=40), nullable=False),
        sa.Column('bank_account_masked', sa.String(length=40), nullable=False),
        sa.Column('ifsc_code', sa.String(length=20), nullable=False),
        sa.Column('cancelled_cheque_key', sa.String(length=160), nullable=False),
        sa.Column('cancelled_cheque_verified', sa.Boolean(), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='compliance',
    )
    op.create_table(
        'legal_documents',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('folder_name', sa.String(length=80), nullable=False),
        sa.Column('description', sa.String(length=140), nullable=False),
        sa.Column('file_count', sa.Integer(), nullable=False),
        sa.Column('s3_key_prefix', sa.String(length=140), nullable=False),
        schema='compliance',
    )
    op.create_table(
        'automation_rules',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('trigger_event', sa.String(length=120), nullable=False),
        sa.Column('condition_expr', sa.String(length=200), nullable=False),
        sa.Column('action_expr', sa.String(length=200), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('last_fired_at', sa.DateTime(timezone=True), nullable=True),
        schema='core_iam',
    )
    op.create_table(
        'backup_snapshots',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('engine', sa.String(length=24), nullable=False),
        sa.Column('artifact_path', sa.String(length=260), nullable=False),
        sa.Column('size_bytes', sa.Integer(), nullable=False),
        sa.Column('sha256_checksum', sa.String(length=64), nullable=False),
        sa.Column('restore_verified', sa.Boolean(), nullable=False),
        sa.Column('tables_verified', sa.Integer(), nullable=False),
        sa.Column('rpo_target', sa.String(length=32), nullable=False),
        sa.Column('status', sa.String(length=32), nullable=False),
        sa.Column('triggered_by', sa.String(length=120), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        schema='core_iam',
    )
    op.create_table(
        'role_permissions',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('role_name', sa.String(length=40), nullable=False),
        sa.Column('module_id', sa.Integer(), nullable=False),
        sa.Column('module_name', sa.String(length=60), nullable=False),
        sa.Column('access_level', sa.String(length=1), nullable=False),
        schema='core_iam',
    )
    op.create_index('ix_role_permissions_role_name', 'role_permissions', ['role_name'], unique=False, schema='core_iam')
    op.create_table(
        'roles',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('name', sa.String(length=40), nullable=False, unique=True),
        sa.Column('display_name', sa.String(length=80), nullable=False),
        sa.Column('description', sa.String(length=200), nullable=False),
        sa.Column('is_system', sa.Boolean(), nullable=False),
        sa.Column('created_by', sa.String(length=120), nullable=False),
        schema='core_iam',
    )
    op.create_table(
        'users',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('email', sa.String(length=120), nullable=False, unique=True),
        sa.Column('full_name', sa.String(length=120), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('role_name', sa.String(length=40), nullable=False),
        sa.Column('mfa_enabled', sa.Boolean(), nullable=False),
        sa.Column('mfa_secret', sa.String(length=255), nullable=True),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.Column('must_reset_password', sa.Boolean(), nullable=False),
        sa.Column('invited_by', sa.String(length=120), nullable=True),
        sa.Column('last_active_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        schema='core_iam',
    )
    op.create_index('ix_users_email', 'users', ['email'], unique=True, schema='core_iam')
    op.create_index('ix_users_role_name', 'users', ['role_name'], unique=False, schema='core_iam')
    op.create_table(
        'contracts',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('document_name', sa.String(length=140), nullable=False),
        sa.Column('counterparty', sa.String(length=140), nullable=False),
        sa.Column('contract_type', sa.String(length=32), nullable=False),
        sa.Column('expires_label', sa.String(length=32), nullable=False),
        sa.Column('expires_on', sa.Date(), nullable=True),
        sa.Column('amc_value_inr', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('auto_renew_alert', sa.Boolean(), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='crm',
    )
    op.create_table(
        'crm_accounts',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('name', sa.String(length=140), nullable=False, unique=True),
        sa.Column('gstin', sa.String(length=20), nullable=False),
        sa.Column('active_projects', sa.Integer(), nullable=False),
        sa.Column('total_billed', sa.String(length=32), nullable=False),
        sa.Column('open_tickets', sa.Integer(), nullable=False),
        schema='crm',
    )
    op.create_table(
        'deals',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('title', sa.String(length=140), nullable=False),
        sa.Column('account_name', sa.String(length=140), nullable=False),
        sa.Column('value_inr', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('meta_label', sa.String(length=80), nullable=False),
        sa.Column('stage', sa.String(length=32), nullable=False),
        sa.Column('probability_pct', sa.Integer(), nullable=False),
        sa.Column('source', sa.String(length=32), nullable=False),
        sa.Column('badge', sa.String(length=24), nullable=True),
        sa.Column('provisioned_project_id', sa.String(length=36), nullable=True),
        sa.Column('last_activity_at', sa.DateTime(timezone=True), nullable=False),
        schema='crm',
    )
    op.create_table(
        'interaction_logs',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('actor_name', sa.String(length=100), nullable=False),
        sa.Column('account_name', sa.String(length=140), nullable=False),
        sa.Column('summary', sa.String(), nullable=False),
        sa.Column('date_label', sa.String(length=32), nullable=False),
        sa.Column('follow_up_task_id', sa.String(length=40), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        schema='crm',
    )
    op.create_table(
        'quotations',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('quote_code', sa.String(length=40), nullable=False, unique=True),
        sa.Column('client_name', sa.String(length=140), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('supply_type', sa.String(length=16), nullable=False),
        sa.Column('value_excl_gst', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('gst_amount', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('total_amount', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('valid_until', sa.String(length=32), nullable=False),
        sa.Column('notes', sa.String(), nullable=False),
        sa.Column('created_label', sa.String(length=32), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='crm',
    )
    op.create_table(
        'accounts',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('account_type', sa.String(length=32), nullable=False),
        sa.Column('balance', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('currency', sa.String(length=8), nullable=False),
        schema='finance',
    )
    op.create_table(
        'bank_statement_lines',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('account_id', sa.String(length=36), nullable=True),
        sa.Column('txn_date', sa.String(length=32), nullable=False),
        sa.Column('narration', sa.String(length=200), nullable=False),
        sa.Column('utr_reference', sa.String(length=64), nullable=False),
        sa.Column('amount', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('direction', sa.String(length=16), nullable=False),
        sa.Column('matched_reference', sa.String(length=60), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        schema='finance',
    )
    op.create_table(
        'expenses',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('reference', sa.String(length=40), nullable=False, unique=True),
        sa.Column('expense_type', sa.String(length=24), nullable=False),
        sa.Column('category', sa.String(length=60), nullable=False),
        sa.Column('submitted_by', sa.String(length=100), nullable=False),
        sa.Column('cost_center', sa.String(length=80), nullable=False),
        sa.Column('amount', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('tds_deducted', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('vendor_gstin', sa.String(length=20), nullable=False),
        sa.Column('input_gst_amount', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('has_tax_invoice', sa.Boolean(), nullable=False),
        sa.Column('receipt_key', sa.String(length=200), nullable=False),
        sa.Column('project_id', sa.String(length=36), nullable=True),
        sa.Column('payout_status', sa.String(length=24), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='finance',
    )
    op.create_table(
        'grant_ledgers',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('grant_name', sa.String(length=120), nullable=False),
        sa.Column('budget_head', sa.String(length=60), nullable=False),
        sa.Column('allocated_amount', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('utilized_amount', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('health', sa.String(length=24), nullable=False),
        schema='finance',
    )
    op.create_table(
        'invoices',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('invoice_number', sa.String(length=40), nullable=False, unique=True),
        sa.Column('client_name', sa.String(length=140), nullable=False),
        sa.Column('client_gstin', sa.String(length=20), nullable=False),
        sa.Column('project_id', sa.String(length=36), nullable=True),
        sa.Column('supply_type', sa.String(length=16), nullable=False),
        sa.Column('subtotal', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('cgst', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('sgst', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('igst', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('total_amount', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('tds_amount', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('net_receivable', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('due_date', sa.String(length=32), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        schema='finance',
    )
    op.create_table(
        'journal_entries',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('entry_date', sa.Date(), nullable=False),
        sa.Column('reference', sa.String(length=80), nullable=False),
        sa.Column('description', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        schema='finance',
    )
    op.create_table(
        'payments',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('direction', sa.String(length=16), nullable=False),
        sa.Column('invoice_id', sa.String(length=36), nullable=True),
        sa.Column('expense_id', sa.String(length=36), nullable=True),
        sa.Column('account_id', sa.String(length=36), nullable=True),
        sa.Column('payment_mode', sa.String(length=16), nullable=False),
        sa.Column('utr_reference', sa.String(length=64), nullable=False),
        sa.Column('amount', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('tds_withheld', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('payment_date', sa.String(length=32), nullable=False),
        sa.Column('recon_status', sa.String(length=24), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        schema='finance',
    )
    op.create_table(
        'payroll_runs',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('period_label', sa.String(length=32), nullable=False),
        sa.Column('total_payout', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='finance',
    )
    op.create_table(
        'appraisals',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('employee_name', sa.String(length=120), nullable=False),
        sa.Column('period_label', sa.String(length=32), nullable=False),
        sa.Column('self_rating', sa.Numeric(precision=3, scale=1), nullable=False),
        sa.Column('self_notes', sa.String(), nullable=False),
        sa.Column('manager_rating', sa.Numeric(precision=3, scale=1), nullable=False),
        sa.Column('manager_notes', sa.String(), nullable=False),
        sa.Column('increment_pct', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        schema='hrms',
    )
    op.create_table(
        'attendance_locks',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('period_label', sa.String(length=32), nullable=False, unique=True),
        sa.Column('locked_by', sa.String(length=120), nullable=False),
        sa.Column('lop_summary_json', sa.JSON(), nullable=True),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.Column('locked_at', sa.DateTime(timezone=True), nullable=False),
        schema='hrms',
    )
    op.create_table(
        'attendance_logs',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('user_id', sa.String(length=64), nullable=False),
        sa.Column('employee_name', sa.String(length=120), nullable=False),
        sa.Column('work_date', sa.Date(), nullable=False),
        sa.Column('source', sa.String(length=24), nullable=False),
        sa.Column('mode_detail', sa.String(length=140), nullable=False),
        sa.Column('checkin_time', sa.String(length=16), nullable=False),
        sa.Column('verification_payload', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(*['user_id', 'work_date'], name='uq_attendance_user_date'),
        schema='hrms',
    )
    op.create_table(
        'attendance_regularizations',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('employee_name', sa.String(length=120), nullable=False),
        sa.Column('work_date', sa.Date(), nullable=False),
        sa.Column('requested_time', sa.String(length=16), nullable=False),
        sa.Column('reason', sa.String(length=240), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        schema='hrms',
    )
    op.create_table(
        'employee_profiles',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('user_id', sa.String(length=36), nullable=True),
        sa.Column('full_name', sa.String(length=120), nullable=False),
        sa.Column('email', sa.String(length=120), nullable=False),
        sa.Column('title', sa.String(length=100), nullable=False),
        sa.Column('department', sa.String(length=80), nullable=False),
        sa.Column('reports_to', sa.String(length=100), nullable=False),
        sa.Column('location', sa.String(length=80), nullable=False),
        sa.Column('phone', sa.String(length=32), nullable=False),
        sa.Column('emergency_contact', sa.String(length=120), nullable=False),
        sa.Column('bank_account_masked', sa.String(length=40), nullable=False),
        sa.Column('ifsc_code', sa.String(length=20), nullable=False),
        sa.Column('pan_encrypted', sa.String(), nullable=False),
        sa.Column('aadhaar_encrypted', sa.String(), nullable=False),
        sa.Column('pan_masked', sa.String(length=24), nullable=False),
        sa.Column('aadhaar_masked', sa.String(length=24), nullable=False),
        sa.Column('compensation_history', sa.JSON(), nullable=True),
        sa.Column('joined_date', sa.String(length=32), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='hrms',
    )
    op.create_table(
        'holidays',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('holiday_date', sa.Date(), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('region', sa.String(length=60), nullable=False),
        sa.Column('is_optional', sa.Boolean(), nullable=False),
        schema='hrms',
    )
    op.create_table(
        'leave_requests',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('reference', sa.String(length=32), nullable=False, unique=True),
        sa.Column('employee_name', sa.String(length=120), nullable=False),
        sa.Column('leave_type', sa.String(length=32), nullable=False),
        sa.Column('days', sa.Integer(), nullable=False),
        sa.Column('date_label', sa.String(length=40), nullable=False),
        sa.Column('project_team', sa.String(length=80), nullable=False),
        sa.Column('overlap_warning', sa.Boolean(), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='hrms',
    )
    op.create_table(
        'leave_types',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('code', sa.String(length=16), nullable=False, unique=True),
        sa.Column('name', sa.String(length=60), nullable=False),
        sa.Column('annual_quota', sa.Integer(), nullable=False),
        sa.Column('carry_forward', sa.Boolean(), nullable=False),
        sa.Column('requires_approval', sa.Boolean(), nullable=False),
        schema='hrms',
    )
    op.create_table(
        'okrs',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('objective', sa.String(length=180), nullable=False),
        sa.Column('owner_name', sa.String(length=100), nullable=False),
        sa.Column('quarter', sa.String(length=24), nullable=False),
        sa.Column('key_results', sa.JSON(), nullable=True),
        sa.Column('progress_pct', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='hrms',
    )
    op.create_table(
        'policy_acknowledgments',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('policy_name', sa.String(length=100), nullable=False),
        sa.Column('ack_pct', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='hrms',
    )
    op.create_table(
        'user_policy_acceptances',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('user_id', sa.String(length=36), nullable=False),
        sa.Column('policy_name', sa.String(length=100), nullable=False),
        sa.Column('signature_hash', sa.String(length=120), nullable=False),
        sa.Column('accepted_at', sa.DateTime(timezone=True), nullable=False),
        schema='hrms',
    )
    op.create_index('ix_user_policy_acceptances_user_id', 'user_policy_acceptances', ['user_id'], unique=False, schema='hrms')
    op.create_table(
        'cloud_resources',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('resource_name', sa.String(length=120), nullable=False),
        sa.Column('provider', sa.String(length=40), nullable=False),
        sa.Column('project_tag', sa.String(length=100), nullable=False),
        sa.Column('monthly_cost_inr', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('sync_source', sa.String(length=40), nullable=False),
        sa.Column('last_synced_at', sa.DateTime(timezone=True), nullable=True),
        schema='infra',
    )
    op.create_table(
        'domains_ssl',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('item_name', sa.String(length=140), nullable=False),
        sa.Column('vendor', sa.String(length=80), nullable=False),
        sa.Column('expires_label', sa.String(length=40), nullable=False),
        sa.Column('auto_renew', sa.String(length=24), nullable=False),
        schema='infra',
    )
    op.create_table(
        'hardware_assets',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('asset_name', sa.String(length=140), nullable=False),
        sa.Column('serial_number', sa.String(length=60), nullable=False, unique=True),
        sa.Column('holder_name', sa.String(length=100), nullable=False),
        sa.Column('warranty_until', sa.String(length=32), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='infra',
    )
    op.create_table(
        'incidents',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('code', sa.String(length=24), nullable=False, unique=True),
        sa.Column('service_name', sa.String(length=100), nullable=False),
        sa.Column('severity', sa.String(length=24), nullable=False),
        sa.Column('mttr_label', sa.String(length=40), nullable=False),
        sa.Column('root_cause', sa.String(length=200), nullable=False),
        sa.Column('timeline_notes', sa.String(), nullable=False),
        sa.Column('action_items', sa.String(), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='infra',
    )
    op.create_table(
        'saas_licenses',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('tool_name', sa.String(length=120), nullable=False),
        sa.Column('vendor', sa.String(length=80), nullable=False),
        sa.Column('seat_count', sa.Integer(), nullable=False),
        sa.Column('assigned_to', sa.String(length=140), nullable=False),
        sa.Column('monthly_cost_inr', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('renewal_label', sa.String(length=40), nullable=False),
        sa.Column('auto_renew', sa.Boolean(), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='infra',
    )
    op.create_table(
        'secrets_metadata',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('key_name', sa.String(length=100), nullable=False, unique=True),
        sa.Column('environment', sa.String(length=24), nullable=False),
        sa.Column('owner', sa.String(length=80), nullable=False),
        sa.Column('last_rotated', sa.String(length=32), nullable=False),
        sa.Column('last_rotated_on', sa.Date(), nullable=True),
        sa.Column('rotation_interval_days', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='infra',
    )
    op.create_table(
        'servers_gpu_nodes',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('specs', sa.String(length=120), nullable=False),
        sa.Column('services', sa.String(length=140), nullable=False),
        sa.Column('gpu_pct', sa.Integer(), nullable=False),
        sa.Column('disk_pct', sa.Integer(), nullable=False),
        sa.Column('ram_pct', sa.Integer(), nullable=False),
        sa.Column('cpu_temp_c', sa.Integer(), nullable=False),
        sa.Column('last_heartbeat_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='infra',
    )
    op.create_table(
        'applicants',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('full_name', sa.String(length=120), nullable=False),
        sa.Column('college_track', sa.String(length=120), nullable=False),
        sa.Column('cohort_code', sa.String(length=24), nullable=False),
        sa.Column('stage', sa.String(length=32), nullable=False),
        sa.Column('badge', sa.String(length=24), nullable=True),
        sa.Column('github_url', sa.String(length=200), nullable=False),
        sa.Column('portfolio_url', sa.String(length=200), nullable=False),
        schema='internships',
    )
    op.create_table(
        'cohorts',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('code', sa.String(length=24), nullable=False, unique=True),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('progress_pct', sa.Integer(), nullable=False),
        sa.Column('end_date', sa.Date(), nullable=True),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='internships',
    )
    op.create_table(
        'intern_standups',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('intern_name', sa.String(length=120), nullable=False),
        sa.Column('summary', sa.String(), nullable=False),
        sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=False),
        schema='internships',
    )
    op.create_table(
        'interns',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('user_id', sa.String(length=36), nullable=True),
        sa.Column('full_name', sa.String(length=120), nullable=False),
        sa.Column('track', sa.String(length=60), nullable=False),
        sa.Column('mentor_name', sa.String(length=100), nullable=False),
        sa.Column('duration_label', sa.String(length=24), nullable=False),
        sa.Column('monthly_stipend', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('github_handle', sa.String(length=80), nullable=False),
        sa.Column('noc_uploaded', sa.Boolean(), nullable=False),
        sa.Column('noc_document_key', sa.String(length=200), nullable=False),
        sa.Column('offer_letter_signed', sa.Boolean(), nullable=False),
        sa.Column('nda_signed', sa.Boolean(), nullable=False),
        sa.Column('signed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('end_date', sa.Date(), nullable=True),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='internships',
    )
    op.create_table(
        'mentor_reviews',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('intern_name', sa.String(length=120), nullable=False),
        sa.Column('mentor_name', sa.String(length=100), nullable=False),
        sa.Column('code_quality', sa.Integer(), nullable=False),
        sa.Column('punctuality', sa.Integer(), nullable=False),
        sa.Column('problem_solving', sa.Integer(), nullable=False),
        sa.Column('ownership', sa.Integer(), nullable=False),
        sa.Column('ppo_score_pct', sa.Integer(), nullable=False),
        sa.Column('eligibility', sa.String(length=24), nullable=False),
        sa.Column('notes', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        schema='internships',
    )
    op.create_table(
        'adrs',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('code', sa.String(length=24), nullable=False, unique=True),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.Column('date_label', sa.String(length=32), nullable=False),
        sa.Column('author', sa.String(length=80), nullable=False),
        sa.Column('context_md', sa.String(), nullable=False),
        sa.Column('decision_md', sa.String(), nullable=False),
        sa.Column('consequences_md', sa.String(), nullable=False),
        schema='kb',
    )
    op.create_table(
        'brand_assets',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('asset_name', sa.String(length=120), nullable=False),
        sa.Column('category', sa.String(length=40), nullable=False),
        sa.Column('format_label', sa.String(length=20), nullable=False),
        sa.Column('description', sa.String(length=200), nullable=False),
        sa.Column('hex_or_meta', sa.String(length=80), nullable=False),
        sa.Column('download_content', sa.String(), nullable=False),
        sa.Column('mime_type', sa.String(length=80), nullable=False),
        sa.Column('file_size_label', sa.String(length=24), nullable=False),
        schema='kb',
    )
    op.create_table(
        'meeting_minutes',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('meeting_title', sa.String(length=140), nullable=False),
        sa.Column('attendees', sa.String(length=240), nullable=False),
        sa.Column('agenda_notes', sa.String(), nullable=False),
        sa.Column('owner_name', sa.String(length=100), nullable=False),
        sa.Column('action_text', sa.String(length=240), nullable=False),
        sa.Column('done', sa.Boolean(), nullable=False),
        sa.Column('converted_task_code', sa.String(length=24), nullable=True),
        schema='kb',
    )
    op.create_table(
        'sops',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('title', sa.String(length=140), nullable=False),
        sa.Column('department', sa.String(length=60), nullable=False),
        sa.Column('department_steps', sa.String(length=80), nullable=False),
        sa.Column('content_markdown', sa.String(), nullable=False),
        sa.Column('read_stats', sa.String(length=40), nullable=False),
        sa.Column('read_confirmations', sa.JSON(), nullable=True),
        schema='kb',
    )
    op.create_table(
        'wiki_pages',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('slug', sa.String(length=80), nullable=False, unique=True),
        sa.Column('section', sa.String(length=80), nullable=False),
        sa.Column('title', sa.String(length=140), nullable=False),
        sa.Column('version_num', sa.Integer(), nullable=False),
        sa.Column('meta_label', sa.String(length=160), nullable=False),
        sa.Column('body', sa.String(), nullable=False),
        sa.Column('code_snippet', sa.String(), nullable=False),
        schema='kb',
    )
    op.create_table(
        'bug_reports',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('code', sa.String(length=24), nullable=False, unique=True),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('project_name', sa.String(length=140), nullable=False),
        sa.Column('severity', sa.String(length=24), nullable=False),
        sa.Column('owner_name', sa.String(length=100), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        schema='projects',
    )
    op.create_table(
        'projects',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('name', sa.String(length=140), nullable=False),
        sa.Column('project_type', sa.String(length=24), nullable=False),
        sa.Column('client_name', sa.String(length=140), nullable=True),
        sa.Column('lead_name', sa.String(length=100), nullable=False),
        sa.Column('quoted_hours', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('logged_hours', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('budget_burn_pct', sa.Integer(), nullable=False),
        sa.Column('health', sa.String(length=24), nullable=False),
        sa.Column('deal_id', sa.String(length=36), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        schema='projects',
    )
    op.create_table(
        'releases',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('version', sa.String(length=40), nullable=False),
        sa.Column('project_name', sa.String(length=140), nullable=False),
        sa.Column('environment', sa.String(length=32), nullable=False),
        sa.Column('release_date', sa.String(length=32), nullable=False),
        sa.Column('uat_status', sa.String(length=24), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.Column('changelog_notes', sa.String(), nullable=False),
        sa.Column('rollback_plan', sa.String(), nullable=False),
        sa.Column('signed_off_at', sa.DateTime(timezone=True), nullable=True),
        schema='projects',
    )
    op.create_table(
        'rice_features',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('project_name', sa.String(length=140), nullable=False),
        sa.Column('feature_name', sa.String(length=160), nullable=False),
        sa.Column('reach', sa.Integer(), nullable=False),
        sa.Column('impact', sa.Numeric(precision=4, scale=2), nullable=False),
        sa.Column('confidence', sa.Integer(), nullable=False),
        sa.Column('effort', sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column('rice_score', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='projects',
    )
    op.create_table(
        'roadmap_items',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('product_name', sa.String(length=120), nullable=False),
        sa.Column('version_label', sa.String(length=140), nullable=False),
        sa.Column('progress_pct', sa.Integer(), nullable=False),
        sa.Column('health', sa.String(length=24), nullable=False),
        schema='projects',
    )
    op.create_table(
        'sprints',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('name', sa.String(length=80), nullable=False),
        sa.Column('date_range', sa.String(length=40), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        schema='projects',
    )
    op.create_table(
        'task_comments',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('task_code', sa.String(length=24), nullable=False),
        sa.Column('author_name', sa.String(length=100), nullable=False),
        sa.Column('body', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        schema='projects',
    )
    op.create_index('ix_task_comments_task_code', 'task_comments', ['task_code'], unique=False, schema='projects')
    op.create_table(
        'tasks',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('code', sa.String(length=24), nullable=False, unique=True),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('project_id', sa.String(length=36), nullable=True),
        sa.Column('sprint_id', sa.String(length=36), nullable=True),
        sa.Column('stage', sa.String(length=32), nullable=False),
        sa.Column('story_points', sa.Integer(), nullable=False),
        sa.Column('priority', sa.String(length=24), nullable=True),
        sa.Column('assignee_name', sa.String(length=100), nullable=True),
        sa.Column('task_type', sa.String(length=16), nullable=False),
        sa.Column('pr_url', sa.String(length=240), nullable=False),
        sa.Column('due_label', sa.String(length=32), nullable=False),
        schema='projects',
    )
    op.create_table(
        'time_logs',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('task_code', sa.String(length=24), nullable=False),
        sa.Column('user_name', sa.String(length=100), nullable=False),
        sa.Column('hours', sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column('billable', sa.Boolean(), nullable=False),
        sa.Column('notes', sa.String(), nullable=False),
        sa.Column('logged_at', sa.DateTime(timezone=True), nullable=False),
        schema='projects',
    )
    op.create_table(
        'legal_vault_files',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('folder_id', sa.String(length=36), nullable=False),
        sa.Column('filename', sa.String(length=160), nullable=False),
        sa.Column('content_type', sa.String(length=80), nullable=False),
        sa.Column('byte_size', sa.Integer(), nullable=False),
        sa.Column('s3_object_key', sa.String(length=240), nullable=False),
        sa.Column('encrypted_payload', sa.String(), nullable=False),
        sa.Column('sha256_hash', sa.String(length=64), nullable=False),
        sa.Column('uploaded_by', sa.String(length=120), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['folder_id'], ['compliance.legal_documents.id']),
        schema='compliance',
    )
    op.create_table(
        'user_sessions',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('user_id', sa.String(length=36), nullable=False),
        sa.Column('ip_address', sa.String(length=64), nullable=False),
        sa.Column('user_agent', sa.String(length=200), nullable=False),
        sa.Column('revoked', sa.Boolean(), nullable=False),
        sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['core_iam.users.id']),
        schema='core_iam',
    )
    op.create_table(
        'contacts',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('account_id', sa.String(length=36), nullable=True),
        sa.Column('account_name', sa.String(length=140), nullable=False),
        sa.Column('full_name', sa.String(length=120), nullable=False),
        sa.Column('designation', sa.String(length=80), nullable=False),
        sa.Column('email', sa.String(length=140), nullable=False),
        sa.Column('phone', sa.String(length=32), nullable=False),
        sa.Column('linkedin_url', sa.String(length=200), nullable=False),
        sa.Column('is_primary', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['account_id'], ['crm.crm_accounts.id']),
        schema='crm',
    )
    op.create_table(
        'quotation_items',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('quotation_id', sa.String(length=36), nullable=False),
        sa.Column('description', sa.String(length=200), nullable=False),
        sa.Column('sac_code', sa.String(length=16), nullable=False),
        sa.Column('qty', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('rate', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('line_total', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.ForeignKeyConstraint(['quotation_id'], ['crm.quotations.id']),
        schema='crm',
    )
    op.create_table(
        'credit_notes',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('credit_note_number', sa.String(length=40), nullable=False, unique=True),
        sa.Column('invoice_id', sa.String(length=36), nullable=False),
        sa.Column('reason', sa.String(length=200), nullable=False),
        sa.Column('subtotal', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('cgst', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('sgst', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('igst', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('total_amount', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['invoice_id'], ['finance.invoices.id']),
        schema='finance',
    )
    op.create_table(
        'invoice_items',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('invoice_id', sa.String(length=36), nullable=False),
        sa.Column('description', sa.String(length=200), nullable=False),
        sa.Column('sac_code', sa.String(length=16), nullable=False),
        sa.Column('qty', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('rate', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('line_total', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.ForeignKeyConstraint(['invoice_id'], ['finance.invoices.id']),
        schema='finance',
    )
    op.create_table(
        'journal_lines',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('journal_entry_id', sa.String(length=36), nullable=False),
        sa.Column('account_id', sa.String(length=36), nullable=False),
        sa.Column('debit', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('credit', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.ForeignKeyConstraint(['account_id'], ['finance.accounts.id']),
        sa.ForeignKeyConstraint(['journal_entry_id'], ['finance.journal_entries.id']),
        schema='finance',
    )
    op.create_table(
        'payslips',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('payroll_run_id', sa.String(length=36), nullable=False),
        sa.Column('recipient_name', sa.String(length=120), nullable=False),
        sa.Column('recipient_type', sa.String(length=24), nullable=False),
        sa.Column('payable_days', sa.Integer(), nullable=False),
        sa.Column('lop_days', sa.Integer(), nullable=False),
        sa.Column('gross_pay', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('pf_deduction', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('pt_deduction', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('tds_deduction', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('net_pay', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.ForeignKeyConstraint(['payroll_run_id'], ['finance.payroll_runs.id']),
        schema='finance',
    )
    op.create_table(
        'asset_assignments',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('asset_id', sa.String(length=36), nullable=False),
        sa.Column('asset_name', sa.String(length=140), nullable=False),
        sa.Column('holder_name', sa.String(length=100), nullable=False),
        sa.Column('assigned_by', sa.String(length=100), nullable=False),
        sa.Column('condition_notes', sa.String(length=200), nullable=False),
        sa.Column('handover_pdf_issued', sa.Boolean(), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.Column('assigned_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('returned_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['asset_id'], ['infra.hardware_assets.id']),
        schema='infra',
    )
    op.create_table(
        'certificates',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('cert_verification_code', sa.String(length=40), nullable=False, unique=True),
        sa.Column('intern_id', sa.String(length=36), nullable=True),
        sa.Column('intern_name', sa.String(length=120), nullable=False),
        sa.Column('track', sa.String(length=60), nullable=False),
        sa.Column('cert_type', sa.String(length=32), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.Column('issued_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['intern_id'], ['internships.interns.id']),
        schema='internships',
    )
    op.create_index('ix_certificates_cert_verification_code', 'certificates', ['cert_verification_code'], unique=True, schema='internships')
    op.create_table(
        'interview_scorecards',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('applicant_id', sa.String(length=36), nullable=False),
        sa.Column('interviewer_name', sa.String(length=120), nullable=False),
        sa.Column('technical_score', sa.Integer(), nullable=False),
        sa.Column('problem_solving_score', sa.Integer(), nullable=False),
        sa.Column('communication_score', sa.Integer(), nullable=False),
        sa.Column('recommendation', sa.String(length=24), nullable=False),
        sa.Column('notes', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['applicant_id'], ['internships.applicants.id']),
        schema='internships',
    )
    op.create_index('ix_interview_scorecards_applicant_id', 'interview_scorecards', ['applicant_id'], unique=False, schema='internships')
    op.create_table(
        'wiki_revisions',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('wiki_page_id', sa.String(length=36), nullable=False),
        sa.Column('version_num', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=140), nullable=False),
        sa.Column('body', sa.String(), nullable=False),
        sa.Column('code_snippet', sa.String(), nullable=False),
        sa.Column('edited_by', sa.String(length=100), nullable=False),
        sa.Column('change_summary', sa.String(length=200), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['wiki_page_id'], ['kb.wiki_pages.id']),
        schema='kb',
    )
    op.create_table(
        'change_requests',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('code', sa.String(length=24), nullable=False, unique=True),
        sa.Column('project_id', sa.String(length=36), nullable=False),
        sa.Column('description', sa.String(length=240), nullable=False),
        sa.Column('extra_cost', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.ForeignKeyConstraint(['project_id'], ['projects.projects.id']),
        schema='projects',
    )
    op.create_table(
        'milestones',
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('project_id', sa.String(length=36), nullable=False),
        sa.Column('title', sa.String(length=140), nullable=False),
        sa.Column('amount', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('due_date', sa.String(length=32), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.ForeignKeyConstraint(['project_id'], ['projects.projects.id']),
        schema='projects',
    )

    if is_pg:
        op.execute(sa.text(
            "ALTER TABLE kb.wiki_pages ADD COLUMN IF NOT EXISTS search_tsv tsvector "
            "GENERATED ALWAYS AS (to_tsvector('english', coalesce(title,'') || ' ' || coalesce(section,'') || ' ' || coalesce(body,'') || ' ' || coalesce(code_snippet,''))) STORED" 
        ))
        op.execute(sa.text("CREATE INDEX IF NOT EXISTS ix_kb_wiki_pages_search_tsv ON kb.wiki_pages USING GIN (search_tsv)"))
        for stmt in PG_RLS_AND_PARTITIONING_STATEMENTS:
            op.execute(sa.text(stmt))


def downgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    op.drop_table('milestones', schema='projects')
    op.drop_table('change_requests', schema='projects')
    op.drop_table('wiki_revisions', schema='kb')
    op.drop_table('interview_scorecards', schema='internships')
    op.drop_table('certificates', schema='internships')
    op.drop_table('asset_assignments', schema='infra')
    op.drop_table('payslips', schema='finance')
    op.drop_table('journal_lines', schema='finance')
    op.drop_table('invoice_items', schema='finance')
    op.drop_table('credit_notes', schema='finance')
    op.drop_table('quotation_items', schema='crm')
    op.drop_table('contacts', schema='crm')
    op.drop_table('user_sessions', schema='core_iam')
    op.drop_table('legal_vault_files', schema='compliance')
    op.drop_table('time_logs', schema='projects')
    op.drop_table('tasks', schema='projects')
    op.drop_table('task_comments', schema='projects')
    op.drop_table('sprints', schema='projects')
    op.drop_table('roadmap_items', schema='projects')
    op.drop_table('rice_features', schema='projects')
    op.drop_table('releases', schema='projects')
    op.drop_table('projects', schema='projects')
    op.drop_table('bug_reports', schema='projects')
    op.drop_table('wiki_pages', schema='kb')
    op.drop_table('sops', schema='kb')
    op.drop_table('meeting_minutes', schema='kb')
    op.drop_table('brand_assets', schema='kb')
    op.drop_table('adrs', schema='kb')
    op.drop_table('mentor_reviews', schema='internships')
    op.drop_table('interns', schema='internships')
    op.drop_table('intern_standups', schema='internships')
    op.drop_table('cohorts', schema='internships')
    op.drop_table('applicants', schema='internships')
    op.drop_table('servers_gpu_nodes', schema='infra')
    op.drop_table('secrets_metadata', schema='infra')
    op.drop_table('saas_licenses', schema='infra')
    op.drop_table('incidents', schema='infra')
    op.drop_table('hardware_assets', schema='infra')
    op.drop_table('domains_ssl', schema='infra')
    op.drop_table('cloud_resources', schema='infra')
    op.drop_table('user_policy_acceptances', schema='hrms')
    op.drop_table('policy_acknowledgments', schema='hrms')
    op.drop_table('okrs', schema='hrms')
    op.drop_table('leave_types', schema='hrms')
    op.drop_table('leave_requests', schema='hrms')
    op.drop_table('holidays', schema='hrms')
    op.drop_table('employee_profiles', schema='hrms')
    op.drop_table('attendance_regularizations', schema='hrms')
    op.drop_table('attendance_logs', schema='hrms')
    op.drop_table('attendance_locks', schema='hrms')
    op.drop_table('appraisals', schema='hrms')
    op.drop_table('payroll_runs', schema='finance')
    op.drop_table('payments', schema='finance')
    op.drop_table('journal_entries', schema='finance')
    op.drop_table('invoices', schema='finance')
    op.drop_table('grant_ledgers', schema='finance')
    op.drop_table('expenses', schema='finance')
    op.drop_table('bank_statement_lines', schema='finance')
    op.drop_table('accounts', schema='finance')
    op.drop_table('quotations', schema='crm')
    op.drop_table('interaction_logs', schema='crm')
    op.drop_table('deals', schema='crm')
    op.drop_table('crm_accounts', schema='crm')
    op.drop_table('contracts', schema='crm')
    op.drop_table('users', schema='core_iam')
    op.drop_table('roles', schema='core_iam')
    op.drop_table('role_permissions', schema='core_iam')
    op.drop_table('backup_snapshots', schema='core_iam')
    op.drop_table('automation_rules', schema='core_iam')
    op.drop_table('legal_documents', schema='compliance')
    op.drop_table('knowledge_partners', schema='compliance')
    op.drop_table('grants', schema='compliance')
    op.drop_table('grant_tranches', schema='compliance')
    op.drop_table('compliance_obligations', schema='compliance')
    op.drop_table('webhook_deliveries', schema='audit')
    op.drop_table('notification_queue', schema='audit')
    op.drop_table('audit_logs', schema='audit')
    if is_pg:
        for sch in reversed(ALL_SCHEMAS):
            op.execute(sa.text(f"DROP SCHEMA IF EXISTS {sch} CASCADE"))
