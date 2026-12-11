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
  items: { actor: string; message: string; time: string }[];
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
  section: string;
  title: string;
  meta: string;
  body: string;
  code: string;
}
