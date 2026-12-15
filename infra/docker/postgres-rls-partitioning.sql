-- PostgreSQL 16 Monthly Partitioning for audit.audit_logs and Row-Level Security (RLS) Policies

CREATE OR REPLACE FUNCTION audit.ensure_monthly_partition(target_ts timestamptz)
RETURNS void
LANGUAGE plpgsql
AS $$
DECLARE
    m_start date := date_trunc('month', target_ts)::date;
    m_end date := (date_trunc('month', target_ts) + interval '1 month')::date;
    part_name text := format('audit_logs_%s', to_char(m_start, 'YYYY_MM'));
    is_part char(1);
BEGIN
    SELECT c.relkind INTO is_part
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'audit' AND c.relname = 'audit_logs';

    IF is_part = 'p' THEN
        EXECUTE format(
            'CREATE TABLE IF NOT EXISTS audit.%I PARTITION OF audit.audit_logs FOR VALUES FROM (%L) TO (%L)',
            part_name,
            m_start::timestamptz,
            m_end::timestamptz
        );
    END IF;
END;
$$;

DO $$
DECLARE
    rel_kind char(1);
BEGIN
    SELECT c.relkind INTO rel_kind
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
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

-- PostgreSQL Row-Level Security (RLS) policies on scoped self/personal tables
DO $$
BEGIN
    IF to_regclass('finance.payslips') IS NOT NULL THEN
        ALTER TABLE finance.payslips ENABLE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS rls_payslips_isolation ON finance.payslips;
        CREATE POLICY rls_payslips_isolation ON finance.payslips
            USING (
                COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')
                OR recipient_name = current_setting('app.user_name', true)
            );
    END IF;

    IF to_regclass('finance.expenses') IS NOT NULL THEN
        ALTER TABLE finance.expenses ENABLE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS rls_expenses_isolation ON finance.expenses;
        CREATE POLICY rls_expenses_isolation ON finance.expenses
            USING (
                COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')
                OR submitted_by = current_setting('app.user_name', true)
            );
    END IF;

    IF to_regclass('hrms.employee_profiles') IS NOT NULL THEN
        ALTER TABLE hrms.employee_profiles ENABLE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS rls_employee_profiles_isolation ON hrms.employee_profiles;
        CREATE POLICY rls_employee_profiles_isolation ON hrms.employee_profiles
            USING (
                COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')
                OR user_id = current_setting('app.user_id', true)
                OR full_name = current_setting('app.user_name', true)
            );
    END IF;

    IF to_regclass('hrms.attendance_logs') IS NOT NULL THEN
        ALTER TABLE hrms.attendance_logs ENABLE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS rls_attendance_logs_isolation ON hrms.attendance_logs;
        CREATE POLICY rls_attendance_logs_isolation ON hrms.attendance_logs
            USING (
                COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')
                OR user_id = current_setting('app.user_id', true)
                OR employee_name = current_setting('app.user_name', true)
            );
    END IF;

    IF to_regclass('hrms.leave_requests') IS NOT NULL THEN
        ALTER TABLE hrms.leave_requests ENABLE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS rls_leave_requests_isolation ON hrms.leave_requests;
        CREATE POLICY rls_leave_requests_isolation ON hrms.leave_requests
            USING (
                COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')
                OR employee_name = current_setting('app.user_name', true)
            );
    END IF;

    IF to_regclass('internships.interns') IS NOT NULL THEN
        ALTER TABLE internships.interns ENABLE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS rls_interns_isolation ON internships.interns;
        CREATE POLICY rls_interns_isolation ON internships.interns
            USING (
                COALESCE(current_setting('app.user_role', true), '') IN ('', 'Founder', 'Admin', 'Finance', 'Operations', 'Auditor', 'Tech Lead')
                OR full_name = current_setting('app.user_name', true)
            );
    END IF;
END;
$$;
