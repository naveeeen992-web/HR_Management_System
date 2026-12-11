import type { AccessLevel, DateRangeFilter, RoleName } from '../types/nuvamos';

export const DEMO_USER_CREDENTIALS: {
  role: RoleName;
  name: string;
  email: string;
  password: string;
}[] = [
  { role: 'Founder', name: 'Vikram Nair', email: 'founder@nuvam.in', password: 'Founder#Nuvam26' },
  { role: 'Admin', name: 'System Admin', email: 'admin@nuvam.in', password: 'Admin#Nuvam26' },
  { role: 'Operations', name: 'Meena Krishnan', email: 'ops@nuvam.in', password: 'Ops#Nuvam26' },
  { role: 'Finance', name: 'Priya Finance', email: 'finance@nuvam.in', password: 'Finance#Nuvam26' },
  { role: 'Tech Lead', name: 'Karthik Raja', email: 'lead@nuvam.in', password: 'Lead#Nuvam26' },
  { role: 'Engineer', name: 'Divya S', email: 'divya@nuvam.in', password: 'Eng#Nuvam26' },
  { role: 'Intern', name: 'Aarav Menon', email: 'aarav@nuvam.in', password: 'Intern#Nuvam26' },
  { role: 'Auditor', name: 'CA Ravi', email: 'ca.ravi@nuvam.in', password: 'Audit#Nuvam26' },
];

const TOKEN_KEY = 'peoplesync_access_token';

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    // ignore storage restriction
  }
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers);
  if (!headers.has('Content-Type') && init.body) {
    headers.set('Content-Type', 'application/json');
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  let res = await fetch(path, { ...init, headers, credentials: 'include' });
  if (res.status === 401 && !path.includes('/auth/login') && !path.includes('/auth/refresh')) {
    const refreshRes = await fetch('/api/v1/auth/refresh', {
      method: 'POST',
      credentials: 'include',
    });
    if (refreshRes.ok) {
      const refreshed = (await refreshRes.json()) as { access_token: string };
      setStoredToken(refreshed.access_token);
      headers.set('Authorization', `Bearer ${refreshed.access_token}`);
      res = await fetch(path, { ...init, headers, credentials: 'include' });
    }
  }

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const err = (await res.json()) as { detail?: string };
      if (err.detail) detail = err.detail;
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

async function apiFetchText(path: string): Promise<string> {
  const token = getStoredToken();
  const headers = new Headers();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const res = await fetch(path, { headers, credentials: 'include' });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.text();
}

export interface ApiUser {
  id: string;
  email: string;
  full_name: string;
  role_name: RoleName;
  mfa_enabled: boolean;
  status: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: ApiUser;
  rbac_matrix: Record<RoleName, AccessLevel[]>;
}

export async function checkBackendHealth(): Promise<boolean> {
  try {
    const res = await fetch('/health');
    return res.ok;
  } catch {
    return false;
  }
}

export async function loginApi(
  email: string,
  password: string,
  totpCode?: string,
): Promise<LoginResponse> {
  const data = await apiFetch<LoginResponse>('/api/v1/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password, totp_code: totpCode || null }),
  });
  setStoredToken(data.access_token);
  return data;
}

export async function registerApi(
  fullName: string,
  email: string,
  password: string,
  roleName: RoleName,
): Promise<LoginResponse> {
  const data = await apiFetch<LoginResponse>('/api/v1/auth/register', {
    method: 'POST',
    body: JSON.stringify({
      full_name: fullName,
      email,
      password,
      role_name: roleName,
    }),
  });
  setStoredToken(data.access_token);
  return data;
}

export async function fetchMeApi(): Promise<{
  user: ApiUser;
  permissions: AccessLevel[];
  rbac_matrix: Record<RoleName, AccessLevel[]>;
}> {
  return apiFetch('/api/v1/auth/me');
}

export async function logoutApi(): Promise<void> {
  try {
    await apiFetch('/api/v1/auth/logout', { method: 'POST' });
  } finally {
    setStoredToken(null);
  }
}

export async function safeGet<T>(path: string): Promise<T | null> {
  try {
    return await apiFetch<T>(path);
  } catch {
    return null;
  }
}

export async function fetchWorkspaceApi<T>(range: DateRangeFilter = 'MTD'): Promise<T> {
  return apiFetch<T>(`/api/v1/dashboard/workspace?range=${range}`);
}

export const apiMutations = {
  decideApproval: (itemId: string, decision: 'Approved' | 'Rejected') =>
    apiFetch<{ id: string; reference: string; status: string }>(
      `/api/v1/dashboard/approvals/${itemId}/decision`,
      { method: 'POST', body: JSON.stringify({ decision }) },
    ),
  addApprovalComment: (itemId: string, comment: string) =>
    apiFetch<{ id: string; item_id: string; reference: string; actor: string; comment: string; time: string }>(
      `/api/v1/dashboard/approvals/${itemId}/comments`,
      { method: 'POST', body: JSON.stringify({ comment }) },
    ),
  createEscalation: (payload: {
    entity_type: 'milestone' | 'project' | 'task';
    entity_title: string;
    project_name: string;
    note: string;
    severity: 'Amber' | 'Red';
  }) =>
    apiFetch<{ status: string; task_code: string; notification_id: string; project_health: string }>(
      '/api/v1/dashboard/escalations',
      { method: 'POST', body: JSON.stringify(payload) },
    ),
  moveTaskStage: (taskCode: string, stage: string) =>
    apiFetch(`/api/v1/projects/tasks/${encodeURIComponent(taskCode)}/stage`, {
      method: 'PATCH',
      body: JSON.stringify({ stage }),
    }),
  moveDealStage: (dealId: string, stage: string) =>
    apiFetch<{ provisioned?: { project_id?: string; invoice_number?: string } }>(
      `/api/v1/crm/deals/${dealId}/stage`,
      { method: 'PATCH', body: JSON.stringify({ stage }) },
    ),
  moveApplicantStage: (applicantId: string, stage: string) =>
    apiFetch(`/api/v1/internships/applicants/${applicantId}/stage`, {
      method: 'PATCH',
      body: JSON.stringify({ stage }),
    }),
  createInvoice: (payload: {
    invoice_number: string;
    client_name: string;
    client_gstin?: string;
    due_date?: string;
    supply_type: 'INTRA' | 'INTER';
    items: { description: string; sac_code?: string; qty: number; rate: number }[];
  }) =>
    apiFetch<{ invoice_number: string; total_amount: string }>('/api/v1/finance/invoices', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  recordInvoicePayment: (
    invoiceId: string,
    payload: { amount: number; payment_mode: 'UPI' | 'NEFT' | 'RTGS' | 'CHEQUE'; utr_reference?: string },
  ) =>
    apiFetch<{ invoice_number: string; invoice_status: string; remaining_balance: string }>(
      `/api/v1/finance/invoices/${invoiceId}/payments`,
      { method: 'POST', body: JSON.stringify(payload) },
    ),
  issueCreditNote: (invoiceId: string, payload: { reason: string; subtotal: number }) =>
    apiFetch<{ invoice_number: string; invoice_status: string }>(
      `/api/v1/finance/invoices/${invoiceId}/credit-notes`,
      { method: 'POST', body: JSON.stringify(payload) },
    ),
  fetchInvoiceDocument: (invoiceId: string) =>
    apiFetchText(`/api/v1/finance/invoices/${invoiceId}/document`),
  fetchPayslipDocument: (payslipId: string) =>
    apiFetchText(`/api/v1/finance/payroll/${payslipId}/document`),
  exportGrantUcCsv: () => apiFetchText('/api/v1/finance/grants/uc?format=csv'),
  exportGstPack: () => apiFetch<Record<string, unknown>>('/api/v1/finance/gst/export'),
  importBankCsv: (payload: { csv_text: string; account_id?: string }) =>
    apiFetch<{ imported: number; matched: number }>('/api/v1/finance/reconciliation/import', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  runMonthlyPayroll: (periodLabel: string) =>
    apiFetch<{ id: string; period_label: string; total_payout: string }>(
      `/api/v1/finance/payroll/run?period_label=${encodeURIComponent(periodLabel)}`,
      { method: 'POST' },
    ),
  recordGrantSpend: (ledgerId: string, payload: { amount: number; description: string }) =>
    apiFetch<{ id: string; utilized_amount: string; health: string }>(
      `/api/v1/finance/grants/${ledgerId}/spend`,
      { method: 'POST', body: JSON.stringify(payload) },
    ),
  createQuotation: (payload: { quote_code: string; client_name: string; subtotal_inr: number }) =>
    apiFetch<{ quote_code: string }>('/api/v1/crm/quotations', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  submitExpense: (payload: { category: string; cost_center: string; amount: number }) =>
    apiFetch<{ reference: string }>('/api/v1/finance/expenses', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  applyLeave: (payload: { leave_type: string; days: number; date_label: string }) =>
    apiFetch<{ reference: string }>('/api/v1/hrms/leaves', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  createTask: (payload: { title: string; stage?: string }) =>
    apiFetch<{ code: string }>('/api/v1/projects/tasks', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  createDeal: (payload: { title: string; account_name: string; value_inr: number }) =>
    apiFetch<{ id: string }>('/api/v1/crm/deals', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  createApplicant: (payload: { full_name: string; college_track: string; cohort_code?: string }) =>
    apiFetch<{ id: string }>('/api/v1/internships/applicants', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  decideExpense: (expenseId: string, decision: 'Approved' | 'Rejected') =>
    apiFetch(`/api/v1/finance/expenses/${expenseId}/decision?decision=${decision}`, {
      method: 'POST',
    }),
  logTime: (payload: { task_code: string; project_id?: string; hours: number; billable?: boolean; notes?: string }) =>
    apiFetch<{ id: string; burn_alert: boolean }>('/api/v1/projects/time-logs', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  signoffMilestone: (milestoneId: string) =>
    apiFetch<{ triggered_invoice?: string | null }>(
      `/api/v1/projects/milestones/${milestoneId}/signoff`,
      { method: 'POST' },
    ),
  decideChangeRequest: (crId: string, decision: 'Approved' | 'Rejected') =>
    apiFetch<{ code: string; status: string }>(
      `/api/v1/projects/change-requests/${crId}/decision`,
      { method: 'POST', body: JSON.stringify({ decision }) },
    ),
  updateTask: (
    taskCode: string,
    payload: { pr_url?: string; stage?: string; priority?: string; assignee_name?: string },
  ) =>
    apiFetch(`/api/v1/projects/tasks/${encodeURIComponent(taskCode)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  addTaskComment: (taskCode: string, bodyText: string) =>
    apiFetch(`/api/v1/projects/tasks/${encodeURIComponent(taskCode)}/comments`, {
      method: 'POST',
      body: JSON.stringify({ body: bodyText }),
    }),
  updateBugStatus: (bugId: string, status: 'Open' | 'In Progress' | 'Resolved' | 'Done') =>
    apiFetch(`/api/v1/projects/bugs/${bugId}`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),
  signoffRelease: (releaseId: string, changelogNotes: string) =>
    apiFetch<{ kb_synced: boolean }>(
      `/api/v1/projects/releases/${releaseId}/signoff`,
      { method: 'POST', body: JSON.stringify({ changelog_notes: changelogNotes }) },
    ),
  testAutomationRule: (ruleId: string) =>
    apiFetch<{ rule: string; match_count: number; matched_entities: string[] }>(
      `/api/v1/admin/rules/${ruleId}/test`,
      { method: 'POST' },
    ),
  issueCertificate: (certId: string) =>
    apiFetch<{ certificate: { cert_verification_code: string; status: string } }>(
      `/api/v1/internships/certificates/${certId}/issue`,
      { method: 'POST' },
    ),
  updateRbacCell: (role_name: RoleName, module_id: number, access_level: AccessLevel) =>
    apiFetch('/api/v1/admin/rbac', {
      method: 'PUT',
      body: JSON.stringify({ role_name, module_id, access_level }),
    }),
  markNotificationRead: (notifId: string) =>
    apiFetch(`/api/v1/admin/notifications/${notifId}/read`, { method: 'POST' }),
};

export function connectEventsSocket(onEvent: (event: { type: string; payload: unknown }) => void): () => void {
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const ws = new WebSocket(`${proto}//${window.location.host}/ws/events`);
  ws.onmessage = (ev) => {
    try {
      const parsed = JSON.parse(ev.data) as { type: string; payload: unknown };
      onEvent(parsed);
    } catch {
      // ignore malformed messages
    }
  };
  return () => ws.close();
}

