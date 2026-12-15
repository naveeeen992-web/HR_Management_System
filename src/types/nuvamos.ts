export type RoleName =
  | 'Founder'
  | 'Admin'
  | 'Operations'
  | 'Finance'
  | 'Tech Lead'
  | 'Engineer'
  | 'Intern'
  | 'Auditor';

export type DateRangeFilter = 'MTD' | 'QTD' | 'YTD';

export type AccessLevel = 'F' | 'W' | 'R' | 'S' | 'N';

export type ModuleId = 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10;

export interface KpiItem {
  label: string;
  value: string;
  delta: string;
}

export interface TableBlock {
  kind: 't';
  id: string;
  title: string;
  columns: string[];
  rows: string[][];
  filter?: string;
  mode?: 'appr' | 'audit';
}

export interface KanbanCard {
  id: string;
  title: string;
  meta?: string;
  badge?: string;
}

export interface KanbanColumn {
  name: string;
  cards: KanbanCard[];
}

export interface KanbanBlock {
  kind: 'kb';
  id: string;
  title: string;
  columns: KanbanColumn[];
}

export interface BarBlock {
  kind: 'bar';
  id?: string;
  title: string;
  labels: string[];
  series: number[][];
  names: string[];
  stacked?: boolean;
}

export interface AreaBlock {
  kind: 'area';
  id?: string;
  title: string;
  labels: string[];
  series: number[][];
  names: string[];
}

export interface DonutBlock {
  kind: 'don';
  id?: string;
  title: string;
  items: { label: string; value: number }[];
}

export interface GaugeBlock {
  kind: 'g';
  id?: string;
  title: string;
  value: number;
  max: number;
  unit: string;
}

export interface RadarBlock {
  kind: 'rad';
  id?: string;
  title: string;
  axes: string[];
  series: { name: string; values: number[] }[];
  max: number;
}

export interface ProgressBlock {
  kind: 'pg';
  id: string;
  title: string;
  items: { label: string; percent: number; badge?: string }[];
}

export interface ChecklistBlock {
  kind: 'cl';
  id: string;
  title: string;
  items: string[];
  initialDone: number;
}

export interface HeatmapBlock {
  kind: 'hm';
  id?: string;
  title: string;
  rows: string[];
  days?: string[];
  values?: number[][];
}

export interface CalendarEvent {
  day: number;
  label: string;
  tone: 'ok' | 'wn' | 'bd' | 'ac';
}

export interface CalendarBlock {
  kind: 'cal';
  id?: string;
  title: string;
  events: CalendarEvent[];
}

export interface CardGridBlock {
  kind: 'cd';
  id: string;
  title?: string;
  cards: { title: string; subtitle?: string; detail?: string; badge?: string }[];
}

export interface FeedBlock {
  kind: 'fd';
  id: string;
  title: string;
  items: {
    id?: string;
    actor: string;
    account_name?: string;
    message: string;
    time: string;
    follow_up_task_id?: string | null;
  }[];
}

export interface AlertBlock {
  kind: 'al';
  id: string;
  text: string;
}

export interface CalculatorBlock {
  kind: 'calc';
  mode: 'q' | 'i';
}

export interface KpiBlock {
  kind: 'k';
  id: string;
  items: KpiItem[];
}

export interface RbacBlock {
  kind: 'rbac';
}

export interface RuleBlock {
  kind: 'rule';
}

export interface QrBlock {
  kind: 'qr';
}

export interface WikiBlock {
  kind: 'wk';
}

export interface BrandBlock {
  kind: 'br';
}

export interface TimerBlock {
  kind: 'tm';
}

export type Block =
  | KpiBlock
  | TableBlock
  | KanbanBlock
  | BarBlock
  | AreaBlock
  | DonutBlock
  | GaugeBlock
  | RadarBlock
  | ProgressBlock
  | ChecklistBlock
  | HeatmapBlock
  | CalendarBlock
  | CardGridBlock
  | FeedBlock
  | AlertBlock
  | CalculatorBlock
  | RbacBlock
  | RuleBlock
  | QrBlock
  | WikiBlock
  | BrandBlock
  | TimerBlock;

export interface ModuleTab {
  title: string;
  blocks: Block[];
}

export interface ModuleDef {
  id: ModuleId;
  name: string;
  icon: string;
  pillar: 0 | 1 | 2 | 3;
  description: string;
  tabs: ModuleTab[];
}

export interface ApprovalAuditEntry {
  action: string;
  actor: string;
  old?: Record<string, unknown> | null;
  new?: Record<string, unknown> | null;
  time: string;
}

export interface ApprovalCommentEntry {
  actor: string;
  comment: string;
  time: string;
}

export interface ApprovalDetail {
  entity_type: string;
  reference: string;
  comments: ApprovalCommentEntry[];
  audit_trail: ApprovalAuditEntry[];
}

export interface TaskDetailItem {
  id: string;
  code: string;
  title: string;
  stage: string;
  story_points: number;
  priority: string;
  assignee_name: string;
  task_type: string;
  pr_url: string;
  comments: ApprovalCommentEntry[];
}

export interface ScorecardEntry {
  id: string;
  interviewer: string;
  technical: number;
  problem_solving: number;
  communication: number;
  recommendation: string;
  notes: string;
  time: string;
}

export interface InternDetailItem {
  id: string;
  full_name: string;
  track: string;
  mentor_name: string;
  github_handle: string;
  noc_uploaded: boolean;
  offer_letter_signed: boolean;
  nda_signed: boolean;
  status: string;
  end_date: string | null;
}

export interface Employee360Item {
  id: string;
  user_id: string | null;
  full_name: string;
  email: string;
  title: string;
  department: string;
  reports_to: string;
  location: string;
  phone: string;
  emergency_contact: string;
  bank_account_masked: string;
  ifsc_code: string;
  pan_masked: string;
  aadhaar_masked: string;
  has_kyc_vault: boolean;
  compensation_history: { date: string; ctc: string; note: string }[];
  joined_date: string | null;
  status: string;
}

export interface OkrDetailItem {
  id: string;
  objective: string;
  owner_name: string;
  quarter: string;
  progress_pct: number;
  status: string;
  key_results: { title: string; progress_pct: number }[];
}

export interface AppraisalDetailItem {
  id: string;
  employee_name: string;
  period_label: string;
  self_rating: number;
  self_notes: string;
  manager_rating: number | null;
  manager_notes: string;
  increment_pct: number;
  status: string;
}

export interface CrmContactItem {
  id: string;
  full_name: string;
  designation: string;
  email: string;
  phone: string;
  linkedin_url: string;
  is_primary: boolean;
}

export interface Client360Item {
  id: string;
  name: string;
  gstin: string;
  active_projects: number;
  total_billed: string;
  open_tickets: number;
  portal_path: string;
  portal_expires_at: string;
  contacts: CrmContactItem[];
  deals: { id: string; title: string; stage: string; value_inr: number; probability_pct: number }[];
  quotations: { id: string; quote_code: string; value_excl_gst: number; status: string }[];
  contracts: { id: string; document_name: string; contract_type: string; expires_label: string; status: string }[];
}

export interface DealDetailItem {
  id: string;
  title: string;
  account_name: string;
  value_inr: number;
  probability_pct: number;
  stage: string;
  source: string;
}

export interface PublicPortalData {
  client: string;
  gstin: string;
  projects: { id: string; name: string; health: string }[];
  milestones: { id: string; project_id: string; title: string; due_date: string; status: string; amount: string }[];
  invoices: { id: string; invoice_number: string; total_amount: string; due_date: string; status: string }[];
}

export interface GrantTrancheDetailItem {
  id: string;
  grant_name: string;
  tranche_label: string;
  progress_pct: number;
  tracking_id: string;
  dispatched_label: string;
  uc_uploaded: boolean;
  soe_uploaded: boolean;
  audit_report_uploaded: boolean;
  status: string;
}

export interface ComplianceObligationItem {
  id: string;
  form_name: string;
  period: string;
  category: string;
  owner: string;
  due_label: string;
  srn_arn: string;
  status: string;
}

export interface LegalVaultFolderItem {
  id: string;
  folder_name: string;
  description: string;
  file_count: number;
  files: { id: string; filename: string; byte_size: number; uploaded_by: string; sha256_hash: string }[];
}

export interface AnnualStatutoryEvent {
  month: number;
  day: number;
  label: string;
  category: string;
  tone: 'ok' | 'wn' | 'bd' | 'ac';
  status: string;
}

export interface HardwareAssetDetailItem {
  id: string;
  asset_name: string;
  serial_number: string;
  holder_name: string;
  warranty_until: string;
  status: string;
  assignments: {
    id: string;
    holder_name: string;
    condition_notes: string;
    handover_pdf_issued: boolean;
    status: string;
  }[];
}

export interface IncidentDetailItem {
  id: string;
  code: string;
  service_name: string;
  severity: string;
  mttr_label: string;
  root_cause: string;
  timeline_notes: string;
  action_items: string;
  status: string;
}

export interface DrawerState {
  open: boolean;
  title: string;
  type: 'detail' | 'row' | 'form';
  kv?: { label: string; value: string }[];
  rowMode?: 'appr' | 'audit';
  auditActor?: string;
  tableId?: string;
  rowIndex?: number;
  formTitle?: string;
  entityId?: string;
  auditTrail?: ApprovalAuditEntry[];
  comments?: ApprovalCommentEntry[];
  canEscalate?: boolean;
  escalationProject?: string;
  escalationEntityType?: 'milestone' | 'project' | 'task';
  financeKind?: 'invoice' | 'payslip' | 'export';
  exportPackKey?: 'grant-csv' | 'gst-pack';
  projectKind?: 'milestone' | 'cr' | 'bug' | 'release' | 'task';
  taskCode?: string;
  taskPrUrl?: string;
  internKind?: 'applicant' | 'intern' | 'cert';
  scorecards?: ScorecardEntry[];
  internDetail?: InternDetailItem;
  certCode?: string;
  hrmsKind?: 'employee360' | 'appraisal';
  employee360?: Employee360Item;
  appraisalDetail?: AppraisalDetailItem;
  crmKind?: 'client360' | 'deal' | 'quote' | 'csvImport';
  client360?: Client360Item;
  dealDetail?: DealDetailItem;
  compKind?: 'tranche' | 'obligation' | 'vault' | 'newGrant' | 'newPartner';
  trancheDetail?: GrantTrancheDetailItem;
  obligationDetail?: ComplianceObligationItem;
  vaultDetail?: LegalVaultFolderItem;
  infraKind?: 'asset' | 'incident' | 'newIncident' | 'secret';
  assetDetail?: HardwareAssetDetailItem;
  incidentDetail?: IncidentDetailItem;
  kbKind?: 'adr' | 'newAdr';
  adrDetail?: AdrDetailItem;
  adminKind?: 'user' | 'invite' | 'sessions' | 'customRole' | 'twoFactor' | 'auditDiff';
  adminUser?: AdminUserItem;
  adminSessions?: UserSessionItem[];
  auditDetail?: AuditLogDetailItem;
}

export interface NotificationItem {
  id: string;
  title: string;
  category: string;
  moduleId: ModuleId;
  tabIndex: number;
  read?: boolean;
}

export interface WikiPageItem {
  id: string;
  db_id?: string;
  version_num?: number;
  section: string;
  title: string;
  meta: string;
  body: string;
  code: string;
}

export interface WikiRevisionItem {
  id: string;
  wiki_page_id: string;
  version_num: number;
  title: string;
  body: string;
  code_snippet: string;
  edited_by: string;
  change_summary: string;
}

export interface WikiDiffResult {
  from_version: number;
  to_version: number;
  edited_by: string;
  change_summary: string;
  unified_diff: string;
  lines: { kind: 'meta' | 'add' | 'del' | 'ctx'; text: string }[];
}

export interface SopDetailItem {
  id: string;
  title: string;
  department: string;
  department_steps: string;
  content_markdown: string;
  read_stats: string;
  read_confirmations: { user_id?: string; user_name: string; confirmed_at: string }[];
  confirmed_by_me: boolean;
}

export interface AdrDetailItem {
  id: string;
  code: string;
  title: string;
  status: string;
  date_label: string;
  author: string;
  context_md: string;
  decision_md: string;
  consequences_md: string;
}

export interface MomItem {
  id: string;
  meeting_title: string;
  attendees: string;
  agenda_notes: string;
  owner_name: string;
  action_text: string;
  done: boolean;
  converted_task_code: string | null;
}

export interface BrandAssetItem {
  id: string;
  asset_name: string;
  category: string;
  format_label: string;
  description: string;
  hex_or_meta: string;
  file_size_label: string;
}

export interface AdminUserItem {
  id: string;
  email: string;
  full_name: string;
  role_name: string;
  mfa_enabled: boolean;
  status: string;
  must_reset_password: boolean;
  last_active_at: string;
}

export interface UserSessionItem {
  id: string;
  user_id: string;
  full_name: string;
  email: string;
  role_name: string;
  ip_address: string;
  user_agent: string;
  revoked: boolean;
  created_at: string;
}

export interface AutomationRuleItem {
  id: string;
  name: string;
  trigger_event: string;
  condition_expr: string;
  action_expr: string;
  is_active: boolean;
  last_fired_at: string;
}

export interface AuditLogDetailItem {
  id: string;
  timestamp: string;
  actor_id: string;
  actor_name: string;
  ip_address: string;
  module: string;
  action: string;
  entity_type: string;
  entity_id: string;
  old_values: Record<string, unknown> | null;
  new_values: Record<string, unknown> | null;
}

export interface BackupSnapshotItem {
  id: string;
  engine: string;
  artifact_path: string;
  size_bytes: number;
  sha256_checksum: string;
  restore_verified: boolean;
  tables_verified: number;
  rpo_target: string;
  status: string;
  triggered_by: string;
  created_at: string;
}

export interface CustomRoleItem {
  name: string;
  display_name: string;
  description: string;
  is_system: boolean;
  permissions: AccessLevel[];
}
