import type {
  AccessLevel,
  AdrDetailItem,
  AdminUserItem,
  AnnualStatutoryEvent,
  AppraisalDetailItem,
  ApprovalDetail,
  AuditLogDetailItem,
  AutomationRuleItem,
  BackupSnapshotItem,
  BrandAssetItem,
  CalendarEvent,
  Client360Item,
  ComplianceObligationItem,
  CustomRoleItem,
  DateRangeFilter,
  DealDetailItem,
  Employee360Item,
  GrantTrancheDetailItem,
  HardwareAssetDetailItem,
  IncidentDetailItem,
  InternDetailItem,
  KanbanColumn,
  KpiItem,
  LegalVaultFolderItem,
  MomItem,
  NotificationItem,
  OkrDetailItem,
  ScorecardEntry,
  SopDetailItem,
  TaskDetailItem,
  UserSessionItem,
  WikiPageItem,
} from '../types/nuvamos';
import { fetchWorkspaceApi } from './client';

export interface WorkspaceData {
  kpis: Record<string, KpiItem[]>;
  tables: Record<string, string[][]>;
  kanbans: Record<string, KanbanColumn[]>;
  progress: Record<string, { label: string; percent: number; badge?: string }[]>;
  feeds: Record<string, { id?: string; actor: string; account_name?: string; message: string; time: string; follow_up_task_id?: string | null }[]>;
  cards: Record<string, { title: string; subtitle?: string; detail?: string; badge?: string }[]>;
  checklists: Record<string, { items: string[]; done: number }>;
  calendars: Record<string, CalendarEvent[]>;
  charts: Record<string, unknown>;
  alerts: Record<string, string>;
  wikiPages: WikiPageItem[];
  notifications: NotificationItem[];
  approvalIds: string[];
  approvalDetails: Record<string, ApprovalDetail>;
  dateRange?: DateRangeFilter;
  vendorBillIds: string[];
  invoiceIds: string[];
  payslipIds: string[];
  grantLedgerIds: string[];
  bankLineIds: string[];
  clients: { name: string; gstin: string }[];
  milestoneIds: string[];
  changeRequestIds: string[];
  releaseIds: string[];
  bugIds: string[];
  taskDetails: Record<string, TaskDetailItem>;
  projectOptions: { id: string; name: string }[];
  internIds: string[];
  certIds: string[];
  scorecardsByApplicant: Record<string, ScorecardEntry[]>;
  internDetails: Record<string, InternDetailItem>;
  firstRuleId: string | null;
  firstCert: { id: string; code: string; intern_name: string; track: string } | null;
  employeeDetails: Employee360Item[];
  okrDetails: OkrDetailItem[];
  appraisalIds: string[];
  appraisalDetails: Record<string, AppraisalDetailItem>;
  policiesPending: string[];
  crmAccountIds: string[];
  crmAccountDetails: Record<string, Client360Item>;
  quotationIds: string[];
  dealDetails: Record<string, DealDetailItem>;
  grantIds: string[];
  trancheIds: string[];
  trancheDetails: Record<string, GrantTrancheDetailItem>;
  partnerIds: string[];
  obligationIds: string[];
  obligationDetails: Record<string, ComplianceObligationItem>;
  vaultDetails: Record<string, LegalVaultFolderItem>;
  annualStatutoryEvents: AnnualStatutoryEvent[];
  assetIds: string[];
  assetDetails: Record<string, HardwareAssetDetailItem>;
  secretIds: string[];
  incidentIds: string[];
  incidentDetails: Record<string, IncidentDetailItem>;
  sopDetails: SopDetailItem[];
  adrIds: string[];
  adrDetails: Record<string, AdrDetailItem>;
  momItems: MomItem[];
  brandAssets: BrandAssetItem[];
  adminUsers: AdminUserItem[];
  adminSessions: UserSessionItem[];
  automationRules: AutomationRuleItem[];
  auditIds: string[];
  auditDetails: Record<string, AuditLogDetailItem>;
  backupSnapshots: BackupSnapshotItem[];
  rolesList: CustomRoleItem[];
  rbacMatrix: Record<string, AccessLevel[]>;
}

export const EMPTY_WORKSPACE: WorkspaceData = {
  kpis: {},
  tables: {},
  kanbans: {},
  progress: {},
  feeds: {},
  cards: {},
  checklists: {},
  calendars: {},
  charts: {},
  alerts: {},
  wikiPages: [],
  notifications: [],
  approvalIds: [],
  approvalDetails: {},
  dateRange: 'MTD',
  vendorBillIds: [],
  invoiceIds: [],
  payslipIds: [],
  grantLedgerIds: [],
  bankLineIds: [],
  clients: [],
  milestoneIds: [],
  changeRequestIds: [],
  releaseIds: [],
  bugIds: [],
  taskDetails: {},
  projectOptions: [],
  internIds: [],
  certIds: [],
  scorecardsByApplicant: {},
  internDetails: {},
  firstRuleId: null,
  firstCert: null,
  employeeDetails: [],
  okrDetails: [],
  appraisalIds: [],
  appraisalDetails: {},
  policiesPending: [],
  crmAccountIds: [],
  crmAccountDetails: {},
  quotationIds: [],
  dealDetails: {},
  grantIds: [],
  trancheIds: [],
  trancheDetails: {},
  partnerIds: [],
  obligationIds: [],
  obligationDetails: {},
  vaultDetails: {},
  annualStatutoryEvents: [],
  assetIds: [],
  assetDetails: {},
  secretIds: [],
  incidentIds: [],
  incidentDetails: {},
  sopDetails: [],
  adrIds: [],
  adrDetails: {},
  momItems: [],
  brandAssets: [],
  adminUsers: [],
  adminSessions: [],
  automationRules: [],
  auditIds: [],
  auditDetails: {},
  backupSnapshots: [],
  rolesList: [],
  rbacMatrix: {},
};

export async function hydrateFromBackend(range: DateRangeFilter = 'MTD'): Promise<WorkspaceData> {
  return fetchWorkspaceApi<WorkspaceData>(range);
}
