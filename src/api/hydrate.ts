import type {
  ApprovalDetail,
  CalendarEvent,
  DateRangeFilter,
  KanbanColumn,
  KpiItem,
  NotificationItem,
  TaskDetailItem,
  WikiPageItem,
} from '../types/nuvamos';
import { fetchWorkspaceApi } from './client';

export interface WorkspaceData {
  kpis: Record<string, KpiItem[]>;
  tables: Record<string, string[][]>;
  kanbans: Record<string, KanbanColumn[]>;
  progress: Record<string, { label: string; percent: number; badge?: string }[]>;
  feeds: Record<string, { actor: string; message: string; time: string }[]>;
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
  firstRuleId: string | null;
  firstCert: { id: string; code: string; intern_name: string; track: string } | null;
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
  firstRuleId: null,
  firstCert: null,
};

export async function hydrateFromBackend(range: DateRangeFilter = 'MTD'): Promise<WorkspaceData> {
  return fetchWorkspaceApi<WorkspaceData>(range);
}
