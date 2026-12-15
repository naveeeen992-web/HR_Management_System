# PeopleSync Deployment, Migrations & SSR Architecture Notes

## 1. Local & Production Docker Compose Stack
Start PostgreSQL 16, Redis 7, FastAPI (`api`), Celery Worker/Beat, and Nginx + Vite SPA (`web`):
```powershell
docker compose -f infra/docker/docker-compose.yml up -d --build
```
Enable Cloudflare Zero-Trust Tunnel (`cloudflared`) when `CLOUDFLARE_TUNNEL_TOKEN` is set in `.env`:
```powershell
docker compose -f infra/docker/docker-compose.yml --profile tunnel up -d
```

## 2. Alembic Schema Migrations (`apps/api/alembic`)
- **Generate revision**:
  `docker compose -f infra/docker/docker-compose.yml exec api alembic revision --autogenerate -m "initial_10_schemas"`
- **Apply migrations**:
  `docker compose -f infra/docker/docker-compose.yml exec api alembic upgrade head`

## 3. PostgreSQL Row-Level Security (RLS) & Monthly Audit Partitioning
- `infra/docker/postgres-rls-partitioning.sql` & `apps/api/app/core/database.py` enforce RLS policies on `finance.payslips`, `finance.expenses`, `hrms.employee_profiles`, `hrms.attendance_logs`, `hrms.leave_requests`, and `internships.interns`, driven by per-request `set_config('app.user_role', ...)` / `set_config('app.user_name', ...)` in `app/core/rbac.py`.
- `audit.audit_logs` uses PostgreSQL declarative range partitioning (`PARTITION BY RANGE (timestamp)`) with automated monthly child creation via `audit.ensure_monthly_partition(timestamptz)`.

## 4. Next.js SSR Assessment
All 10 core modules are authenticated RBAC views operating behind Cloudflare Zero-Trust Access; `/verify/:cert_code` and `/portal/:token` are public verification/portal views backed by REST endpoints. Because search-engine SEO indexing is explicitly undesired for internal enterprise workspaces, the **React 19 + Vite + Nginx SPA** (`infra/docker/Dockerfile.web`) meets all latency, routing, and WebSocket requirements without Node SSR server overhead.
If public SEO/OpenGraph server-rendered pages become required later, wrap `src/components/PublicVerifyView.tsx` and `src/components/PublicPortalView.tsx` in a Next.js App Router frontend proxying `/api/v1` to FastAPI.
