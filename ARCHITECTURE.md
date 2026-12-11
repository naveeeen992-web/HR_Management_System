a# NuvamOS — System Architecture & Technical Blueprint

> **Document ID:** `NUVAM-ARCH-ERP-2026-V1.0`  
> **Organization:** Nuvam Infotech Private Limited (`nuvam.in`) — Coimbatore, Tamil Nadu, India  
> **Scope:** End-to-end architecture unifying 10 internal operational domains, RBAC security, PostgreSQL 10-schema design, async worker pipelines, frontend integration, deployment topology, and 20-week rollout plan.

---

## 1. Architectural Strategy: Modular Monolith

NuvamOS uses a **Modular Monolith** backend architecture paired with a typed React/TypeScript web client, a Flutter mobile companion app, and isolated client/verification portals.

Why a Modular Monolith over microservices for Nuvam Infotech:
- **High engineering velocity for a small team:** Single FastAPI codebase and deployment unit with clean vertical domain boundaries.
- **Cross-domain ACID transactions:** Approving payroll, posting double-entry ledger lines, locking attendance, and updating grant sub-ledgers occur atomically in one PostgreSQL 16 cluster.
- **Low infrastructure overhead:** Deployable on an OCI Cloud VM or local Linux server via Docker Compose behind Cloudflare Tunnel with zero public ports exposed.

---

## 2. Multi-Tier System Architecture

```mermaid
flowchart TB
    subgraph Clients["1. Presentation & Client Layer"]
        WEB["Web App (React 19 / Next.js + TypeScript)"]
        MOB["Mobile Companion (Flutter · Riverpod + SQLite)"]
        POR["Client & Verify Portals (Magic-Link + nuvam.in/verify/:id)"]
    end

    subgraph Edge["2. Edge, Security & API Gateway"]
        CF["Cloudflare Tunnel & WAF (Zero-Trust Access, TLS, Rate Limit)"]
        AUTH["Auth & RBAC Middleware (Argon2id + Short-lived JWT + HttpOnly Refresh + TOTP 2FA)"]
        API["FastAPI Gateway & WebSockets (/api/v1 REST + OpenAPI)"]
    end

    subgraph Core["3. Core Application Layer — 10 Vertical FastAPI Domains"]
        direction LR
        M1["1. Command Center"]
        M2["2. Finance & GST"]
        M3["3. Projects & R&D"]
        M4["4. Internships"]
        M5["5. HRMS & People"]
        M6["6. CRM & Sales"]
        M7["7. Grants & Legal"]
        M8["8. IT & DevOps"]
        M9["9. Knowledge Base"]
        M10["10. IAM & Audit"]
    end

    subgraph Async["4. Async Workers & Integrations"]
        CEL["Celery Workers + Beat Scheduler (PDFs, QR Certs, Alerts, Backups)"]
        EXT["Integrations (VisionGate AI, Git/CI-CD, Resend SMTP, WhatsApp Cloud, Razorpay/UPI)"]
    end

    subgraph Data["5. Data & Storage Layer"]
        PG[("PostgreSQL 16 (10 Schemas · RLS · JSONB Audit · GIN FTS)")]
        RED[("Redis 7 (Cache · Sessions · Rate Limits · Celery Broker)")]
        OBJ[("OCI / S3 Object Storage (AES-256 · Pre-signed URLs)")]
    end

    Clients --> CF --> AUTH --> API
    API --> Core
    Core --> CEL
    Core --> EXT
    Core --> PG
    Core --> RED
    Core --> OBJ
    CEL --> PG
    CEL --> RED
    CEL --> OBJ
```

---

## 3. Target Technology Stack

| Architecture Layer | Selected Stack | Architectural Rationale |
|---|---|---|
| **Web Frontend** | React 19, TypeScript, Vite (current `src/`) → Next.js App Router target (`/apps/web`) | Strict type safety, modular block/widget rendering, low-latency SPA/SSR dashboards, reusable data grids & SVG charts. |
| **Mobile Companion** | Flutter (Android & iOS) with Riverpod + local SQLite | Offline-capable VisionGate check-in, one-tap Founder approvals, expense receipt capture, push SLA alerts. |
| **Backend API** | Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2.0 (Async) | Clean domain boundaries, native OpenAPI schema generation, shared Python ecosystem for PDF/Excel/QR generation. |
| **Async Workers** | Celery + Redis 7 + Celery Beat | Offloads GST invoice PDFs, tamper-evident QR certificates, T-30/T-15/T-5 compliance alerts, and daily encrypted backups. |
| **Primary Database** | PostgreSQL 16 (Multi-schema + JSONB + `tsvector` GIN + RLS) | ACID double-entry accounting (`numeric(14,2)`), strict FK integrity across domains, Row-Level Security, sub-50ms full-text search. |
| **Object Storage** | OCI Object Storage / S3-compatible bucket | Encrypted MoAs, KYC proofs, receipts, tax invoices, and brand templates served via time-limited pre-signed URLs. |
| **Deployment & Edge** | Docker Compose + Cloudflare Tunnel + Zero Trust Access | Zero open inbound ports on host; automated TLS, WAF, and IP/device policy enforcement. |
| **Auth & Security** | Argon2id, short-lived JWT + HttpOnly refresh, TOTP 2FA | Enforced 2FA for Founder/Finance/Admin, IP session binding, AES-256 secret vault metadata separation. |

---

## 4. Inter-Module Data & Event Flows

Business events cascade across domains through domain services and Celery event tasks rather than manual spreadsheets:

```mermaid
flowchart LR
    CRM["CRM & B2B Sales"] -->|"Deal Won → Provision Project"| PRJ["Projects & R&D"]
    CRM -->|"Approved Quotes / SOW"| FIN["Finance & Central Ledger"]
    PRJ -->|"Billable Milestones & Logged Hours"| FIN
    INT["Internship Engine"] -->|"Active Cohort Stipends"| FIN
    INT -->|"Sprint Task Sync"| PRJ
    HRM["HRMS & Attendance"] -->|"Attendance Lock & LOP / Payroll / Claims"| FIN
    INT <-->|"Biometric / Geo Sync"| HRM
    CMP["Grants & Compliance"] -->|"Grant Tranches, Matching Split & UCs"| FIN
    INF["IT Assets & DevOps"] -->|"Cloud & Infra Spend / Device Custody"| FIN
    INF -->|"Custody & Token Revocation"| HRM
    FIN -->|"Live P&L, Runway & Approvals"| CMD["Executive Command Center"]
    IAM["IAM, Audit & Knowledge Base"] -.->|"RBAC Policy + Immutable Audit Logs"| FIN
    IAM -.->|"MoM → Tasks"| PRJ
```

### Key Automated Handoffs
1. **CRM → Projects & Finance:** Moving a deal to `Won` triggers project workspace creation, assigns Tech Lead, links contract milestones, and queues a kickoff invoice draft.
2. **Projects → Finance & Client Portal:** Client milestone UAT sign-off timestamps both project delivery and invoice trigger eligibility; billable hours feed exact Project P&L margins.
3. **HRMS & Internships → Finance:** Monthly attendance locks on the 28th, computing Loss-of-Pay (LOP) days, staff PF/PT/TDS, and active intern stipends in one payroll batch.
4. **IT & DevOps → HRMS & Finance:** Recurring OCI/Render/Cloudflare/AWS costs feed Project P&L; HRMS offboarding triggers laptop return checks (`NVM-LT-*`) and blocks F&F until asset custody clears.
5. **Grants & Compliance → Finance:** Government grants (e.g., EDII-TN IVP) are ring-fenced in dedicated grant sub-ledgers with company matching splits (90/10) and CA-ready Statement of Expenditure (SoE) / Utilization Certificate (UC) packs.

---

## 5. The 10 Vertical Modules & Boundaries

| # | Pillar | Module | Backend Schema | Primary Responsibilities |
|---|---|---|---|---|
| **1** | Command & Growth | **Command Center** | Reads across all | Role-adapted KPI cockpit, cash runway gauge, RAG delivery pulse, 30/60/90-day statutory radar, unified approval inbox. |
| **6** | Command & Growth | **CRM & Sales** | `crm` | Lead Kanban (`New Lead → Won/Lost`), GSTIN account directory, versioned hourly rate-card quotation builder, MoA/NDA vault, read-only Client Portal. |
| **3** | Command & Growth | **Projects & R&D** | `projects` | Client SOW hub vs. internal R&D (VisionGate), RICE feature backlog, Sprint Kanban, billable task timer, QA triage & releases. |
| **4** | People & Talent | **Internships** | `internships` | Cohort ATS Kanban, batch timeline, digital onboarding & NOC vault, sprint-linked tasks & EOD standups, bi-weekly rubric, QR-verified certificates. |
| **5** | People & Talent | **HRMS & Attendance** | `hrms` | Employee 360° directory, VisionGate webhook attendance heatmap, leave balance & team overlap calendar, quarterly OKRs, onboarding/exit clearances. |
| **2** | Finance & Governance | **Finance & GST** | `finance` | Bank/cash accounts & CSV recon, CGST+SGST/IGST invoice builder with TDS, vendor bills, payroll wizard, ring-fenced grant sub-ledgers, GSTR-1/3B & Project P&L. |
| **7** | Finance & Governance | **Grants & Compliance** | `compliance` | EDII-TN/StartupTN/MSME grant tracker, college/incubator MoU directory, physical courier/tranche checklist, ROC/GST/TDS calendar, encrypted Legal Vault. |
| **8** | Platform & Ops | **IT & DevOps** | `infra` | Hardware & biometric custody registry, local GPU nodes (RTX 4090 / Ollama / InsightFace), cloud spend by provider, SSL/domain expiry countdown, secrets metadata index, uptime & post-mortems. |
| **9** | Platform & Ops | **Knowledge Base** | `kb` | Full-text Markdown Wiki with revisions, department SOPs with read tracking, Architecture Decision Records (ADRs), MoM-to-task converter, Brand Kit. |
| **10** | Platform & Ops | **Admin & Audit** | `core_iam`, `audit` | User directory & 2FA enforcement, interactive RBAC matrix, Trigger → Condition → Action workflow rules, webhook connectors, append-only JSON-diff audit stream, DB backup health. |

---

## 6. PostgreSQL 16 Schema Architecture (10 Logical Schemas)

All 10 modules share one PostgreSQL 16 cluster isolated into logical schemas for cross-domain foreign-key integrity and clean modular boundaries:

| Schema | Core Tables | Key Architectural Rules |
|---|---|---|
| `core_iam` | `users`, `roles`, `permissions`, `role_permissions`, `user_sessions`, `mfa_secrets`, `automation_rules` | UUID PKs, Argon2id hashes, TOTP secrets encrypted at rest, soft-delete timestamps, policy guard source of truth. |
| `finance` | `accounts`, `journal_entries`, `journal_lines`, `invoices`, `invoice_items`, `payments`, `expenses`, `payroll_runs`, `payslips`, `grant_ledgers` | Immutable double-entry ledger; strict `numeric(14,2)` monetary columns; GST breakup (`cgst`, `sgst`, `igst`, `tds`); FKs to `projects` & `compliance.grants`. |
| `projects` | `projects`, `project_members`, `milestones`, `change_requests`, `sprints`, `tasks`, `task_comments`, `time_logs`, `releases` | `project_type` enum (`CLIENT \| INTERNAL_PRODUCT`); tracks `quoted_hours` vs. `logged_hours`; links `milestone_id` to `finance.invoices`. |
| `internships` | `cohorts`, `applicants`, `interview_scorecards`, `interns`, `intern_standups`, `mentor_reviews`, `certificates` | Unique indexed `cert_verification_code` for public QR lookup (`/verify/:id`); links `intern_id` to `core_iam.users` and `projects.tasks`. |
| `hrms` | `employee_profiles`, `attendance_logs`, `leave_types`, `leave_requests`, `holidays`, `okrs`, `policy_acknowledgments` | Unique `(user_id, work_date)` on `attendance_logs`; stores source (`VISIONGATE \| MOBILE_GEO \| MANUAL`) and verification JSONB payload. |
| `crm` | `accounts`, `contacts`, `deals`, `quotations`, `quotation_items`, `contracts`, `interaction_logs` | Versioned quotations (`v1`, `v2`, ...); `deal_id` auto-links to generated `projects.project_id` on stage `WON`. |
| `compliance` | `grants`, `grant_tranches`, `knowledge_partners`, `compliance_obligations`, `compliance_filings`, `legal_documents` | Physical dispatch tracking IDs, statutory due dates, filing SRNs/ARNs, and encrypted S3 object keys. |
| `infra` | `hardware_assets`, `asset_assignments`, `servers_gpu_nodes`, `cloud_resources`, `domains_ssl`, `saas_licenses`, `incidents` | Maps hardware custody to `user_id` and cloud spend to `project_id`; zero-plaintext policy (metadata + rotation status only). |
| `kb` | `wiki_pages`, `wiki_revisions`, `sops`, `adrs`, `meeting_minutes`, `brand_assets` | PostgreSQL `tsvector` GIN index for sub-50ms full-text search across docs, SOPs, and ADRs. |
| `audit` | `audit_logs`, `notification_queue`, `webhook_deliveries` | Append-only partitioned table recording `actor_id`, `ip_address`, `entity_type`, `entity_id`, `old_values` (JSONB), and `new_values` (JSONB). |

---

## 7. Security & RBAC Architecture

### Least-Privilege Access Levels
- **`F` (Full):** Create, Read, Update, Delete, Approve across the module.
- **`W` (Write):** Scoped Create/Edit (e.g., Operations can approve leave/tasks; Tech Lead reviews interns).
- **`R` (Read):** Read-only view (with scoped export where permitted, e.g., External CA).
- **`S` (Self):** Own records only (own claims, tasks, payslips, leave, assigned device).
- **`N` (None):** Hidden in navigation and blocked with `HTTP 403` at FastAPI route & PostgreSQL RLS layers.

### Role × Module Matrix

| Module | Founder / Admin | Operations / PM | Finance | Tech Lead / Mentor | Engineer | Intern | External CA / Auditor |
|---|---|---|---|---|---|---|---|
| 1. Command Center | `F` | `R` (Ops) | `R` (Fin) | `N` | `N` | `N` | `N` |
| 2. Finance & GST | `F` | `W` (Claims) | `F` (No Del) | `S` (Claims) | `S` (Claims) | `S` (Stipend) | `R` + Export |
| 3. Projects & R&D | `F` | `F` | `R` (Hours) | `F` (Assigned) | `W` (Tasks) | `W` (Tasks) | `N` |
| 4. Internships | `F` | `F` | `R` (Stipend) | `W` (Review) | `N` | `S` (Portal) | `N` |
| 5. HRMS & People | `F` | `W` (Leave) | `R` (Payroll) | `W` (Team) | `S` | `S` | `R` (Payroll) |
| 6. CRM & Sales | `F` | `W` | `R` (Quotes) | `R` (Scope) | `N` | `N` | `N` |
| 7. Grants & Legal | `F` | `W` (Tasks) | `W` (UCs) | `R` (Tech) | `N` | `N` | `R` + Export |
| 8. IT & DevOps | `F` | `R` | `R` (Costs) | `F` | `R` (Assets) | `S` (Device) | `N` |
| 9. Knowledge Base | `F` | `F` | `W` (Fin) | `F` | `W` | `R` + MoM | `N` |
| 10. Admin & Audit | `F` | `N` | `R` (Fin Log) | `N` | `N` | `N` | `R` (Audit) |

---

## 8. Frontend Architecture & Current Workspace Mapping

The current workspace implements the web presentation layer in React 19 + TypeScript + Vite, designed to map cleanly onto `/apps/web` in the target monorepo without rewriting UI components.

### Current Codebase Structure (`c:\Users\navee\Downloads\HR NUVAM`)
- **`src/styles/tokens.css` & `src/styles/app.css`**: High-contrast light default with dark theme support, 56px sticky top bar, collapsible 256px/68px sidebar across 4 pillars, 520px slide-over drawers, and mobile bottom-bar breakpoints.
- **`src/types/nuvamos.ts`**: Discriminated union schema (`Block`) covering KPIs, SVG charts (`area`, `bar`, `don`, `g`, `hm`, `pg`), data tables (`t`), Kanban boards (`kb`), calendars (`cal`), checklists (`cl`), GST calculators (`calc`), RBAC matrix (`rbac`), QR verification (`qr`), Wiki (`wk`), and Timer (`tm`).
- **`src/data/rbac.ts` & `src/data/modules.ts`**: Currently holds the static specification seed data and role dashboards (`ROLE_DASHBOARDS`).
- **`src/components/`**:
  - `Shell.tsx` (`Sidebar`, `TopHeader`, `MobileBottomNav`)
  - `BlockRenderer.tsx` (declarative view dispatcher)
  - `Charts.tsx`, `DataWidgets.tsx`, `SpecializedWidgets.tsx`
  - `Overlays.tsx` (`SlideOverDrawer`, `CommandPalette` `⌘K`/`Ctrl+K`)

### Backend Integration Path (Replacing Static Data with FastAPI)
1. **API Client Layer (`src/api/`):** Introduce typed fetch/TanStack Query hooks against `/api/v1/{module}` endpoints with automatic JWT refresh and CSRF/HttpOnly cookie handling.
2. **Server-Driven Permissions:** Hydrate `rbacMatrix` and `role` from `GET /api/v1/auth/me` rather than local state; retain client-side gating purely for UX while FastAPI enforces `Depends(require("<module>:<action>"))`.
3. **Mutations & Optimistic State:** Connect Kanban drag-and-drop (`PATCH /api/v1/projects/tasks/:id`), approval actions (`POST /api/v1/approvals/:id/decision`), GST calculator (`POST /api/v1/finance/invoices` / `POST /api/v1/crm/quotations`), and task timers (`POST /api/v1/projects/time-logs`) directly to FastAPI endpoints.
4. **Real-Time Events:** Subscribe to a FastAPI WebSocket channel (`/ws/events`) to stream live VisionGate attendance check-ins, notification badges, and approval updates.

---

## 9. Target Monorepo & Infrastructure Layout

```text
nuvamos/
├── apps/
│   ├── web/                  # React / Next.js + TypeScript frontend (current src/)
│   ├── api/                  # Python 3.12 FastAPI modular monolith
│   │   ├── app/
│   │   │   ├── core/         # Config, DB session, Argon2id/JWT/2FA, RBAC Depends, Audit middleware
│   │   │   ├── domains/      # 10 isolated vertical packages (finance, projects, hrms, crm, ...)
│   │   │   ├── workers/      # Celery tasks (PDFs, QR certs, statutory reminders, backups)
│   │   │   └── main.py       # FastAPI router mounting + WebSocket hub
│   │   └── alembic/          # Schema-aware migrations (core_iam, finance, projects, ...)
│   └── mobile/               # Flutter companion app (Riverpod + SQLite)
└── infra/
    └── docker/               # docker-compose.yml (PostgreSQL 16, Redis 7, API, Celery, Web, cloudflared)
```

---

## 10. 20-Week Phased Engineering Roadmap & Verification Gates

| Phase | Timeline | Modules Delivered | Key Deliverables |
|---|---|---|---|
| **Phase 1: Core Backbone** | Weeks 1–6 | 10 (IAM/RBAC), 2 (Finance & GST), 3 (Projects & Sprints), 1 (Basic Dashboard) | Auth/2FA, RBAC engine, Postgres schemas, GST Invoice PDF generator, Expense & Grant sub-ledger, Sprint Kanban, Time logging. |
| **Phase 2: People & Growth** | Weeks 7–12 | 4 (Internships), 5 (HRMS & Attendance), 6 (CRM & Quotations) | Intern ATS & QR Certificate portal, VisionGate webhook sync, Leave & Payroll automation, B2B Lead Kanban & Commercial Quotation PDF builder. |
| **Phase 3: Legal & Infra** | Weeks 13–16 | 7 (Grants & Compliance), 8 (IT Assets & DevOps) | EDII-TN tranche checklist, ROC/GST statutory calendar, Legal Vault, Hardware custody, GPU/Cloud inventory, Domain/SSL alerts. |
| **Phase 4: Scale & Intelligence** | Weeks 17–20 | 9 (Knowledge Base), Client Portal, Flutter App, Automation | Markdown Wiki/SOP/ADR hub, MoM-to-Task converter, Read-only Client Portal, No-code Rule Builder, Executive KPI forecasting & Mobile App. |

### Pre-Launch Acceptance Gates
1. **Financial & Tax Accuracy:** Verify CGST+SGST (`9%+9%`) vs. IGST (`18%`), TDS `10%` net receivable math, and Grant vs. Company `90/10` matching split with CA prior to live invoicing.
2. **Security & Penetration Check:** Verify Intern/Engineer JWT tokens return `HTTP 403` on Finance/CRM/Legal endpoints; validate SQLi/XSS protection and S3 pre-signed URL expiry.
3. **Backup & Disaster Recovery:** Dry-run PostgreSQL restore from automated encrypted offsite backup (`RPO < 24h`); verify Cloudflare Tunnel failover and Redis queue persistence.
4. **Legacy Data Migration:** Import existing clients (`COXBIT`, `SIET`, `Kongu`, `Annapoorna`), active projects (`VisionGate`), EDII-TN grant milestones, active intern cohorts (`W26`), and FY opening balances.

