# NuvamOS Database Architecture & Connection Guide

## 1. Suggested Database in `ARCHITECTURE.md`

NuvamOS specifies **PostgreSQL 16** as the primary ACID relational database, paired with:
- **Redis 7** — session/rate-limit cache and Celery task broker
- **OCI Object Storage / S3-Compatible Bucket** — AES-256 encrypted legal docs, KYC, invoices, and backups

### 10 Logical PostgreSQL Schemas
All 10 business domains live in one PostgreSQL 16 cluster isolated into logical schemas ([postgres-init.sql](file:///c:/Users/navee/Downloads/HR%20NUVAM/infra/docker/postgres-init.sql)):
1. `core_iam` — users, roles, `role_permissions`, `user_sessions`, `automation_rules`
2. `finance` — `accounts`, `journal_entries`, `journal_lines`, `invoices`, `invoice_items`, `expenses`, `payroll_runs`, `payslips`, `grant_ledgers` (`numeric(14,2)` precision)
3. `projects` — `projects`, `milestones`, `change_requests`, `sprints`, `tasks`, `time_logs`, `releases`
4. `internships` — `cohorts`, `applicants`, `interns`, `intern_standups`, `mentor_reviews`, `certificates`
5. `hrms` — `employee_profiles`, `attendance_logs`, `leave_requests`, `okrs`, `policy_acknowledgments`
6. `crm` — `crm_accounts`, `deals`, `quotations`, `contracts`, `interaction_logs`
7. `compliance` — `grants`, `grant_tranches`, `knowledge_partners`, `compliance_obligations`, `legal_documents`
8. `infra` — `hardware_assets`, `servers_gpu_nodes`, `cloud_resources`, `domains_ssl`, `secrets_metadata`, `incidents`
9. `kb` — `wiki_pages`, `sops`, `adrs`, `meeting_minutes`
10. `audit` — `audit_logs` (append-only JSONB diff), `notification_queue`, `webhook_deliveries`

---

## 2. Ways to Connect to PostgreSQL 16

### Way 1: Docker Compose (Recommended Full Stack)
Start PostgreSQL 16 (pre-initialized with all 10 schemas via `postgres-init.sql`), Redis 7, FastAPI, and Celery workers:
```powershell
docker compose -f infra/docker/docker-compose.yml up -d postgres redis
```
To start the entire stack including API + Celery Worker + Beat:
```powershell
docker compose -f infra/docker/docker-compose.yml up --build
```

*(Optional)* Expose Postgres port `5432` to host tools (DBeaver/pgAdmin/`psql`) by adding `ports: ["127.0.0.1:5432:5432"]` under `services.postgres` in [docker-compose.yml](file:///c:/Users/navee/Downloads/HR%20NUVAM/infra/docker/docker-compose.yml).

### Way 2: Connect the FastAPI Backend (`DATABASE_URL`)
Copy `apps/api/.env.example` to `apps/api/.env` and set `DATABASE_URL`:
- **Async PostgreSQL 16 (`asyncpg`, used by FastAPI & Alembic against Docker Postgres on port `5433`):**
  ```env
  DATABASE_URL=postgresql+asyncpg://nuvam:nuvam_secure_pw@localhost:5433/nuvamos
  ```
  *(Port `5433` is mapped in [docker-compose.yml](file:///c:/Users/navee/Downloads/HR%20NUVAM/infra/docker/docker-compose.yml) so Docker's PostgreSQL 16 runs cleanly alongside native Windows PostgreSQL on `5432`.)*
- **Inside Docker Compose network:**
  ```env
  DATABASE_URL=postgresql+asyncpg://nuvam:nuvam_secure_pw@postgres:5432/nuvamos
  ```
- **Local Zero-Config Dev Fallback (SQLite async):**
  ```env
  DATABASE_URL=sqlite+aiosqlite:///./nuvamos_dev.db
  ```
  SQLAlchemy automatically maps the 10 schema names using `schema_translate_map` when running on SQLite.

### Way 3: Connect via `psql` CLI
Inside the running Docker container:
```powershell
docker exec -it nuvamos-postgres psql -U nuvam -d nuvamos
```
From host `psql` (when port `5432` is published or connecting to local/OCI Postgres):
```powershell
psql "postgresql://nuvam:nuvam_secure_pw@localhost:5432/nuvamos"
```
Useful `psql` verification commands:
```sql
\dn                    -- list all 10 schemas
\dt finance.*          -- list finance tables
SELECT table_schema, count(*) FROM information_schema.tables
WHERE table_schema IN ('core_iam','finance','projects','internships','hrms','crm','compliance','infra','kb','audit')
GROUP BY table_schema;
```

### Way 4: Connect via GUI Clients (DBeaver / pgAdmin / TablePlus / VS Code PostgreSQL)
- **Host:** `localhost` (or your OCI VM / Cloudflare Tunnel private host)
- **Port:** `5433` (Docker `nuvamos-postgres`) or `5432` (native Windows PostgreSQL)
- **Database:** `nuvamos`
- **Username:** `nuvam`
- **Password:** `nuvam_secure_pw` (or `$POSTGRES_PASSWORD` from `.env`)
- **Schemas:** Expand `Databases → nuvamos → Schemas` to inspect all 10 schemas (`core_iam` through `audit`).

### Way 5: Run Schema-Aware Alembic Migrations
```powershell
cd apps\api
alembic revision --autogenerate -m "initial_10_schemas"
alembic upgrade head
```

### Way 6: Connect Directly from Python (`psycopg2-binary` or `asyncpg`)
```python
import psycopg2
conn = psycopg2.connect("postgresql://nuvam:nuvam_secure_pw@localhost:5432/nuvamos")
```

