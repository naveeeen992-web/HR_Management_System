import type { ModuleDef, ModuleTab, RoleName } from '../types/nuvamos';

export const APPROVALS_COLS = ['Request', 'Type', 'From', 'Amount', 'Status'];
export const INVOICE_COLS = ['Invoice', 'Client', 'Amount', 'Due', 'Status'];
export const PROJECT_COLS = ['Project', 'Type', 'Lead', 'Budget burn', 'Health'];

const APPROVALS_TAB: ModuleTab = {
  title: 'Approvals Queue',
  blocks: [
    {
      kind: 't',
      id: 'approvals-main',
      title: 'Unified inbox · click a row for slide-over preview',
      columns: APPROVALS_COLS,
      rows: [],
      mode: 'appr',
    },
  ],
};

/**
 * Pure structural layout for all 10 PeopleSync modules.
 * Every metric, table row, Kanban card, feed item, chart series, and wiki article
 * is hydrated at runtime from PostgreSQL 16 via GET /api/v1/dashboard/workspace.
 */
export const MODULES: ModuleDef[] = [
  {
    id: 1,
    name: 'Dashboard',
    icon: '◈',
    pillar: 0,
    description: 'Real-time pulse across finance, delivery, talent, grants and decisions.',
    tabs: [
      {
        title: 'Overview Cockpit',
        blocks: [
          { kind: 'k', id: 'founder-cockpit', items: [] },
          { kind: 'area', id: 'rev-burn-area', title: 'Revenue vs burn (₹L)', labels: [], series: [], names: ['Revenue', 'Burn'] },
          { kind: 'fd', id: 'live-activity', title: 'Live activity', items: [] },
          { kind: 'pg', id: 'project-health', title: 'Project health', items: [] },
        ],
      },
      {
        title: 'Financial Health',
        blocks: [
          { kind: 'al', id: 'fin-overdue', text: '' },
          { kind: 'g', id: 'runway-gauge', title: 'Cash runway', value: 0, max: 12, unit: 'months' },
          { kind: 'don', id: 'cash-split-donut', title: 'Operating vs restricted cash', items: [] },
          { kind: 'area', id: 'rev-burn-area', title: 'Revenue vs burn (₹L)', labels: [], series: [], names: ['Revenue', 'Burn'] },
          { kind: 't', id: 'overdue-invoices', title: 'Overdue invoices', columns: INVOICE_COLS, rows: [] },
        ],
      },
      {
        title: 'Delivery Pulse',
        blocks: [
          { kind: 't', id: 'delivery-rag', title: 'Project RAG matrix', columns: PROJECT_COLS, rows: [] },
          { kind: 'hm', id: 'util-heatmap', title: 'Team utilization heatmap', rows: [] },
          { kind: 't', id: 'milestone-risk', title: 'Milestone risk', columns: ['Milestone', 'Project', 'Quoted hrs used', 'Due', 'Status'], rows: [] },
        ],
      },
      {
        title: 'Grants & Compliance Radar',
        blocks: [
          { kind: 'pg', id: 'grant-tranches', title: 'Grant tranche progress', items: [] },
          { kind: 't', id: 'statutory-countdown', title: '30 / 60 / 90-day statutory countdown', columns: ['Obligation', 'Owner', 'Due', 'Window', 'Status'], rows: [] },
        ],
      },
      APPROVALS_TAB,
    ],
  },
  {
    id: 6,
    name: 'CRM & Sales',
    icon: '◎',
    pillar: 0,
    description: 'Outbound leads, quotations, contracts and the client portal.',
    tabs: [
      {
        title: 'Lead Pipeline',
        blocks: [
          { kind: 'al', id: 'crm-alerts', text: '' },
          { kind: 'kb', id: 'crm-pipeline', title: 'Deal funnel', columns: [] },
        ],
      },
      {
        title: 'Accounts & Contacts',
        blocks: [{ kind: 't', id: 'crm-accounts', title: 'Company directory', columns: ['Account', 'GSTIN', 'Active projects', 'Total billed', 'Open tickets'], rows: [] }],
      },
      {
        title: 'Proposals & Quotations',
        blocks: [
          { kind: 'calc', mode: 'q' },
          { kind: 't', id: 'quote-history', title: 'Version history', columns: ['Quote', 'Client', 'Value (excl. GST)', 'Created', 'Status'], rows: [] },
        ],
      },
      {
        title: 'Contracts, MoAs & NDAs',
        blocks: [{ kind: 't', id: 'contracts-repo', title: 'Contract repository', columns: ['Document', 'Counterparty', 'Type', 'Expires', 'Status'], rows: [], filter: 'Signed,Expiring,Pending' }],
      },
      {
        title: 'Client Communication Log',
        blocks: [
          { kind: 'fd', id: 'crm-interactions', title: 'Interaction timeline', items: [] },
          { kind: 'cl', id: 'deal-won-wizard', title: 'Deal Won → provision wizard', items: [], initialDone: 0 },
        ],
      },
      {
        title: 'Client Portal (External)',
        blocks: [
          { kind: 'pg', id: 'portal-stepper', title: 'Milestone stepper (magic-link, read-only)', items: [] },
          { kind: 'cl', id: 'uat-signoff', title: 'UAT sign-off panel', items: [], initialDone: 0 },
          { kind: 'cd', id: 'portal-downloads', title: 'Downloads', cards: [] },
        ],
      },
    ],
  },
  {
    id: 3,
    name: 'Projects & R&D',
    icon: '▤',
    pillar: 0,
    description: 'Client SOW delivery and internal product R&D.',
    tabs: [
      {
        title: 'Portfolio Overview',
        blocks: [
          { kind: 'k', id: 'proj-portfolio', items: [] },
          { kind: 't', id: 'all-engagements', title: 'All engagements', columns: PROJECT_COLS, rows: [], filter: 'Client,Internal' },
        ],
      },
      {
        title: 'Client Projects Hub',
        blocks: [
          { kind: 'cd', id: 'client-hub-card', title: 'Active SOW Hub', cards: [] },
          { kind: 'cl', id: 'milestone-signoff', title: 'Milestone sign-off tracker', items: [], initialDone: 0 },
          { kind: 't', id: 'cr-log', title: 'Change request log', columns: ['CR', 'Description', 'Extra cost', 'Status'], rows: [] },
        ],
      },
      {
        title: 'Internal Products (R&D)',
        blocks: [
          { kind: 't', id: 'rice-backlog', title: 'Feature backlog · RICE prioritizer', columns: ['Feature', 'Reach', 'Impact', 'RICE', 'Status'], rows: [] },
          { kind: 'pg', id: 'visiongate-roadmap', title: 'Product roadmap', items: [] },
        ],
      },
      {
        title: 'Sprints & Kanban',
        blocks: [
          { kind: 'kb', id: 'sprint-24', title: 'Active Sprint', columns: [] },
          { kind: 'area', id: 'burndown-area', title: 'Sprint burndown (points)', labels: [], series: [], names: ['Actual', 'Ideal'] },
        ],
      },
      {
        title: 'Time Tracking & Utilization',
        blocks: [
          { kind: 'tm' },
          { kind: 'pg', id: 'billable-split', title: 'Billable vs non-billable · this week', items: [] },
          { kind: 't', id: 'weekly-timesheet', title: 'Weekly timesheet', columns: ['Task', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Total'], rows: [] },
        ],
      },
      {
        title: 'QA, Bugs & Releases',
        blocks: [
          { kind: 't', id: 'bug-triage', title: 'Bug severity triage', columns: ['Bug', 'Project', 'Severity', 'Owner', 'Status'], rows: [] },
          { kind: 'cl', id: 'regression-checklist', title: 'Regression checklist', items: [], initialDone: 0 },
          { kind: 't', id: 'release-log', title: 'Release log', columns: ['Version', 'Env', 'Date', 'UAT', 'Status'], rows: [] },
        ],
      },
    ],
  },
  {
    id: 4,
    name: 'Internships',
    icon: '✦',
    pillar: 1,
    description: 'Campus talent lifecycle from applicant to certified alumnus.',
    tabs: [
      {
        title: 'Applicant Pipeline (ATS)',
        blocks: [{ kind: 'kb', id: 'ats-w26', title: 'Cohort Pipeline', columns: [] }],
      },
      {
        title: 'Active Interns & Cohorts',
        blocks: [
          { kind: 'pg', id: 'intern-batches', title: 'Batch timeline', items: [] },
          { kind: 't', id: 'intern-roster', title: 'Intern roster', columns: ['Intern', 'Track', 'Mentor', 'Duration', 'Stipend', 'Status'], rows: [] },
        ],
      },
      {
        title: 'Onboarding & Docs',
        blocks: [
          { kind: 'cl', id: 'intern-onboarding', title: 'Digital onboarding stepper', items: [], initialDone: 0 },
          { kind: 't', id: 'doc-vault', title: 'Document vault', columns: ['Document', 'Intern', 'Status'], rows: [] },
        ],
      },
      {
        title: 'Tasks & Daily Standups',
        blocks: [
          { kind: 'kb', id: 'intern-tasks', title: 'Assigned tasks · linked to sprint tickets', columns: [] },
          { kind: 'fd', id: 'intern-standups', title: 'EOD standup log', items: [] },
        ],
      },
      {
        title: 'Mentorship & Reviews',
        blocks: [
          { kind: 'rad', id: 'rubric-bar', title: 'Bi-weekly rubric · radar (1–5)', axes: [], series: [], max: 5 },
          { kind: 'pg', id: 'ppo-eligibility', title: 'PPO conversion eligibility', items: [] },
        ],
      },
      {
        title: 'Certificates & Alumni',
        blocks: [
          { kind: 'qr' },
          { kind: 't', id: 'cert-queue', title: 'Generation queue', columns: ['Cert ID', 'Intern', 'Type', 'Status'], rows: [] },
        ],
      },
    ],
  },
  {
    id: 5,
    name: 'HRMS & Attendance',
    icon: '☺',
    pillar: 1,
    description: 'Directory, biometric attendance, leave, OKRs and exits.',
    tabs: [
      {
        title: 'Employee Directory',
        blocks: [{ kind: 'cd', id: 'org-chart', title: 'Org chart', cards: [] }],
      },
      {
        title: 'Attendance & Shift Logs',
        blocks: [
          { kind: 'hm', id: 'att-heatmap', title: 'Monthly attendance heatmap', rows: [] },
          { kind: 'fd', id: 'hrms-checkins', title: 'Live check-ins · Biometric webhook', items: [] },
        ],
      },
      {
        title: 'Leave Management',
        blocks: [
          { kind: 'k', id: 'hrms-leaves', items: [] },
          { kind: 'cal', id: 'leave-overlap', title: 'Team overlap calendar', events: [] },
        ],
      },
      {
        title: 'Performance & OKRs',
        blocks: [
          { kind: 'pg', id: 'q4-okrs', title: 'Company OKRs', items: [] },
          { kind: 't', id: 'appraisal-review', title: 'Appraisal review', columns: ['Employee', 'Self', 'Manager', 'Increment', 'Status'], rows: [] },
        ],
      },
      {
        title: 'Policies & Onboarding',
        blocks: [
          { kind: 'pg', id: 'policy-acks', title: 'Mandatory acknowledgments', items: [] },
          { kind: 'cl', id: 'newhire-checklist', title: 'New-hire checklist', items: [], initialDone: 0 },
        ],
      },
      {
        title: 'Offboarding & Exit',
        blocks: [
          { kind: 'cl', id: 'exit-clearance', title: 'Exit clearance', items: [], initialDone: 0 },
          { kind: 'al', id: 'hrms-exit', text: '' },
        ],
      },
    ],
  },
  {
    id: 2,
    name: 'Finance & GST',
    icon: '₹',
    pillar: 2,
    description: 'GST invoicing, payables, payroll, grant sub-ledgers and tax.',
    tabs: [
      {
        title: 'Cashflow & Accounts',
        blocks: [
          { kind: 'k', id: 'fin-accounts', items: [] },
          { kind: 'bar', id: 'rev-burn-area', title: 'Monthly inflow / outflow (₹L)', labels: [], series: [], names: ['Inflow', 'Outflow'], stacked: true },
          { kind: 't', id: 'bank-recon', title: 'Bank reconciliation', columns: ['Txn', 'Statement line', 'Ledger match', 'Status'], rows: [] },
        ],
      },
      {
        title: 'Invoicing & Receivables',
        blocks: [
          { kind: 'calc', mode: 'i' },
          { kind: 't', id: 'invoices-ledger', title: 'Invoices', columns: INVOICE_COLS, rows: [], filter: 'Draft,Sent,Paid,Overdue' },
          { kind: 'bar', id: 'aging-bar', title: 'Payment aging (₹L)', labels: [], series: [], names: ['Receivables'] },
        ],
      },
      {
        title: 'Expenses & Payables',
        blocks: [
          { kind: 'don', id: 'spend-donut', title: 'Spend by category', items: [] },
          { kind: 't', id: 'vendor-bills', title: 'Vendor bills ledger', columns: ['Bill', 'Vendor', 'Amount', 'TDS', 'Status'], rows: [], mode: 'appr' },
        ],
      },
      {
        title: 'Payroll & Stipends',
        blocks: [
          { kind: 'cl', id: 'payroll-wizard', title: 'Payroll run wizard', items: ['Lock attendance (28th)', 'Pull LOP days from HRMS', 'Add intern stipends', 'Compute PF / PT / TDS', 'Approve & generate payslips'], initialDone: 2 },
          { kind: 't', id: 'payroll-breakdown', title: 'Salary & stipend breakdown', columns: ['Name', 'Type', 'Payable days', 'Net pay', 'Status'], rows: [] },
        ],
      },
      {
        title: 'Grants & Fund Accounting',
        blocks: [
          { kind: 'k', id: 'fin-grants', items: [] },
          { kind: 'pg', id: 'grant-heads', title: 'Budget head: allocation vs actual', items: [] },
          { kind: 'cd', id: 'grant-exports', cards: [] },
        ],
      },
      {
        title: 'GST, TDS & Tax Center',
        blocks: [
          { kind: 'k', id: 'fin-tax', items: [] },
          { kind: 't', id: 'itc-offset', title: 'ITC vs output GST offset', columns: ['Head', 'Output', 'ITC', 'Net payable'], rows: [] },
          { kind: 'cd', id: 'tax-exports', cards: [] },
        ],
      },
      {
        title: 'Reports & Project P&L',
        blocks: [
          { kind: 'bar', id: 'margin-bar', title: 'Project margin leaderboard (%)', labels: [], series: [], names: ['Net margin'] },
          { kind: 't', id: 'pnl-summary', title: 'P&L summary (YTD)', columns: ['Line', 'Amount'], rows: [] },
        ],
      },
    ],
  },
  {
    id: 7,
    name: 'Grants & Compliance',
    icon: '§',
    pillar: 2,
    description: 'Government grants, MoUs and MCA / ROC statutory filings.',
    tabs: [
      {
        title: 'Active Grants & Vouchers',
        blocks: [
          { kind: 'cd', id: 'active-grants', cards: [] },
          { kind: 'k', id: 'comp-grants', items: [] },
        ],
      },
      {
        title: 'Knowledge Partners & MoUs',
        blocks: [{ kind: 't', id: 'mou-partners', title: 'Institution directory', columns: ['Partner', 'Type', 'Contact', 'Validity', 'Status'], rows: [] }],
      },
      {
        title: 'Milestone & Dispatch Tracker',
        blocks: [
          { kind: 'cl', id: 'tranche-2-cl', title: 'Tranche checklist', items: [], initialDone: 0 },
          { kind: 't', id: 'courier-tracking', title: 'Courier tracking', columns: ['Item', 'Tracking ID', 'Dispatched', 'Ack'], rows: [] },
        ],
      },
      {
        title: 'Statutory Compliance Calendar',
        blocks: [
          { kind: 'cal', id: 'statutory-cal', title: 'Filing calendar', events: [] },
          { kind: 't', id: 'statutory-filings', title: 'Filings', columns: ['Form', 'Period', 'SRN / ARN', 'Status'], rows: [] },
        ],
      },
      {
        title: 'Corporate Legal Vault',
        blocks: [
          { kind: 'cd', id: 'legal-vault', title: 'Encrypted folders', cards: [] },
          { kind: 't', id: 'vault-access-log', title: 'Access log', columns: ['Time', 'User', 'Action', 'Document'], rows: [] },
        ],
      },
    ],
  },
  {
    id: 8,
    name: 'IT & DevOps',
    icon: '▣',
    pillar: 3,
    description: 'Hardware, GPU nodes, cloud, domains, secrets and uptime.',
    tabs: [
      {
        title: 'Hardware & Device Registry',
        blocks: [{ kind: 't', id: 'asset-inventory', title: 'Asset inventory', columns: ['Asset', 'Serial', 'Holder', 'Warranty', 'Status'], rows: [] }],
      },
      {
        title: 'Servers & GPU Nodes',
        blocks: [
          { kind: 'cd', id: 'gpu-nodes', cards: [] },
          { kind: 'pg', id: 'gpu-resources', title: 'Resource allocation', items: [] },
        ],
      },
      {
        title: 'Cloud & Hosting Inventory',
        blocks: [
          { kind: 'bar', id: 'cloud-bar', title: 'Monthly cost by provider (₹k)', labels: [], series: [], names: ['Cost'] },
          { kind: 't', id: 'cloud-resources', title: 'Resources', columns: ['Resource', 'Provider', 'Tag', '₹/mo'], rows: [] },
        ],
      },
      {
        title: 'Domains, SSL & Licenses',
        blocks: [{ kind: 't', id: 'domain-expiry', title: 'Expiry countdown', columns: ['Item', 'Registrar / vendor', 'Expires', 'Auto-renew'], rows: [] }],
      },
      {
        title: 'Secrets & Access Matrix',
        blocks: [
          { kind: 'al', id: 'infra-secrets', text: '' },
          { kind: 't', id: 'secrets-meta', title: 'Encrypted metadata index', columns: ['Key', 'Env', 'Owner', 'Last rotated', 'Status'], rows: [] },
        ],
      },
      {
        title: 'Uptime & Incident Logs',
        blocks: [
          { kind: 'cd', id: 'uptime-services', title: 'Service status', cards: [] },
          { kind: 't', id: 'post-mortems', title: 'Post-mortems', columns: ['ID', 'Service', 'MTTR', 'Root cause', 'Status'], rows: [] },
        ],
      },
    ],
  },
  {
    id: 9,
    name: 'Knowledge Base',
    icon: '❡',
    pillar: 3,
    description: 'Wiki, SOPs, ADRs, meeting minutes and brand.',
    tabs: [
      { title: 'Company Wiki & Docs', blocks: [{ kind: 'wk' }] },
      {
        title: 'Standard Operating Procedures',
        blocks: [{ kind: 'cd', id: 'sops-cards', cards: [] }],
      },
      {
        title: 'Architecture Decisions (ADRs)',
        blocks: [{ kind: 't', id: 'adr-log', title: 'ADR log', columns: ['ID', 'Title', 'Status', 'Date', 'Author'], rows: [] }],
      },
      {
        title: 'Meeting Minutes (MoM)',
        blocks: [{ kind: 'cl', id: 'mom-sprint-review', title: 'Sprint review action items → tasks', items: [], initialDone: 0 }],
      },
      { title: 'Brand Assets & Templates', blocks: [{ kind: 'br' }] },
    ],
  },
  {
    id: 10,
    name: 'Admin & Audit',
    icon: '⛨',
    pillar: 3,
    description: 'Identity, RBAC, automation, integrations, audit and backups.',
    tabs: [
      {
        title: 'User & Role Management',
        blocks: [{ kind: 't', id: 'user-directory', title: 'User directory', columns: ['User', 'Role', '2FA', 'Last active', 'Status'], rows: [] }],
      },
      { title: 'Permission Matrix (RBAC)', blocks: [{ kind: 'rbac' }] },
      {
        title: 'Workflow Automation Rules',
        blocks: [
          { kind: 'rule' },
          { kind: 't', id: 'rule-exec', title: 'Execution history', columns: ['Rule', 'Fired', 'Result', 'Time'], rows: [] },
        ],
      },
      {
        title: 'Integrations & Webhooks',
        blocks: [{ kind: 'cd', id: 'webhooks-cards', cards: [] }],
      },
      {
        title: 'Audit Logs & Security',
        blocks: [{ kind: 't', id: 'audit-stream', title: 'Immutable event stream · click for JSON diff', columns: ['Timestamp', 'Actor', 'IP', 'Module', 'Action', 'Entity'], rows: [], mode: 'audit' }],
      },
      {
        title: 'Backup & System Health',
        blocks: [
          { kind: 'k', id: 'admin-backup', items: [] },
          { kind: 'pg', id: 'backup-storage', title: 'Storage quota', items: [] },
          { kind: 'area', id: 'celery-area', title: 'Celery queue depth (24h)', labels: [], series: [], names: ['Depth'] },
        ],
      },
    ],
  },
];

export const ROLE_DASHBOARDS: Record<Exclude<RoleName, 'Founder'>, ModuleTab[]> = {
  Admin: [
    {
      title: 'Admin Overview',
      blocks: [
        { kind: 'k', id: 'admin-desk', items: [] },
        { kind: 't', id: 'approvals-main', title: 'Approvals', columns: APPROVALS_COLS, rows: [], mode: 'appr' },
        { kind: 'pg', id: 'admin-sys-health', title: 'System health', items: [] },
      ],
    },
    APPROVALS_TAB,
  ],
  Operations: [
    {
      title: 'Operations Desk',
      blocks: [
        { kind: 'k', id: 'ops-desk', items: [] },
        { kind: 'pg', id: 'ops-capacity', title: 'Team capacity', items: [] },
        { kind: 't', id: 'ops-approvals', title: 'My approvals', columns: APPROVALS_COLS, rows: [], mode: 'appr' },
      ],
    },
  ],
  Finance: [
    {
      title: 'Finance Desk',
      blocks: [
        { kind: 'k', id: 'fin-desk', items: [] },
        { kind: 'bar', id: 'aging-bar', title: 'Aging (₹L)', labels: [], series: [], names: ['AR'] },
        { kind: 't', id: 'fin-invoices', title: 'Invoices', columns: INVOICE_COLS, rows: [] },
      ],
    },
  ],
  'Tech Lead': [
    {
      title: 'Engineering Desk',
      blocks: [
        { kind: 'k', id: 'tl-desk', items: [] },
        { kind: 'kb', id: 'tl-sprint', title: 'My sprint', columns: [] },
        { kind: 'pg', id: 'tl-reviews', title: 'Intern reviews due', items: [] },
      ],
    },
  ],
  Engineer: [
    {
      title: 'My Workspace',
      blocks: [
        { kind: 'tm' },
        { kind: 'k', id: 'eng-desk', items: [] },
        { kind: 'kb', id: 'eng-tasks', title: 'My tasks', columns: [] },
      ],
    },
  ],
  Intern: [
    {
      title: 'Intern Portal',
      blocks: [
        { kind: 'k', id: 'intern-desk', items: [] },
        { kind: 'kb', id: 'intern-portal-tasks', title: 'My tasks', columns: [] },
        { kind: 'cl', id: 'intern-standup', title: 'Daily EOD standup', items: [], initialDone: 0 },
      ],
    },
  ],
  Auditor: [
    {
      title: 'Audit Workspace',
      blocks: [
        { kind: 'al', id: 'auditor-ro', text: '' },
        { kind: 'k', id: 'auditor-desk', items: [] },
        { kind: 't', id: 'statutory-filings', title: 'Statutory filings', columns: ['Form', 'Period', 'SRN / ARN', 'Status'], rows: [] },
        { kind: 't', id: 'auditor-trail', title: 'Audit trail (read)', columns: ['Timestamp', 'Actor', 'Module', 'Action'], rows: [], mode: 'audit' },
      ],
    },
  ],
};

export const QUICK_CREATE_ITEMS = [
  'New Task',
  'Log Expense',
  'Create Invoice',
  'New Lead',
  'Add Intern',
  'Apply Leave',
] as const;
