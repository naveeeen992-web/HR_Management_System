import type {
  AccessLevel,
  AuditLogDetailItem,
  DateRangeFilter,
  RoleName,
  UserSessionItem,
  WikiDiffResult,
  WikiRevisionItem,
} from '../types/nuvamos';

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

async function apiFetchBlob(path: string): Promise<Blob> {
  const token = getStoredToken();
  const headers = new Headers();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const res = await fetch(path, { headers, credentials: 'include' });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.blob();
}

export interface PublicVerifyResult {
  valid: boolean;
  cert_id: string;
  intern_name: string;
  track: string;
  cert_type: string;
  status: string;
  issued_at?: string | null;
  issuer: string;
}

export async function verifyCertificatePublicApi(certCode: string): Promise<PublicVerifyResult> {
  const res = await fetch(`/api/v1/verify/${encodeURIComponent(certCode)}`);
  if (!res.ok) {
    throw new Error('Certificate ID not found or invalid');
  }
  return (await res.json()) as PublicVerifyResult;
}

export async function fetchPublicPortalApi<T>(token: string): Promise<T> {
  const res = await fetch(`/api/v1/portal/${encodeURIComponent(token)}`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Invalid or expired Client Portal link' }));
    throw new Error((err as { detail?: string }).detail || 'Portal access denied');
  }
  return (await res.json()) as T;
}

export async function downloadPublicPortalInvoicePdfApi(token: string, invoiceId: string): Promise<Blob> {
  const res = await fetch(
    `/api/v1/portal/${encodeURIComponent(token)}/invoices/${encodeURIComponent(invoiceId)}/pdf`,
  );
  if (!res.ok) {
    throw new Error('Unable to download portal invoice PDF');
  }
  return await res.blob();
}

export async function signoffPublicPortalUatApi(
  token: string,
  payload: { build_version: string; accepted_by: string; milestone_id?: string; remarks?: string },
): Promise<{ signed_off: boolean; client: string; build_version: string }> {
  const res = await fetch(`/api/v1/portal/${encodeURIComponent(token)}/uat-signoff`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error('UAT sign-off failed');
  }
  return (await res.json()) as { signed_off: boolean; client: string; build_version: string };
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
  createQuotation: (payload: {
    quote_code: string;
    client_name: string;
    subtotal_inr: number;
    supply_type?: 'INTRA' | 'INTER';
    items?: { description: string; sac_code?: string; qty: number; rate: number }[];
  }) =>
    apiFetch<{ quote_code: string; id: string }>('/api/v1/crm/quotations', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  downloadQuotationPdf: (quoteId: string) =>
    apiFetchBlob(`/api/v1/crm/quotations/${encodeURIComponent(quoteId)}/pdf`),
  importLeadsCsv: (payload: { csv_text: string; source?: 'LinkedIn' | 'Apollo' | 'Crunchbase' | 'Auto' }) =>
    apiFetch<{ source: string; deals_imported: number; contacts_imported: number }>('/api/v1/crm/leads/import-csv', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateDeal: (dealId: string, payload: { probability_pct?: number; value_inr?: number; stage?: string }) =>
    apiFetch(`/api/v1/crm/deals/${encodeURIComponent(dealId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  addAccountContact: (
    accountId: string,
    payload: { full_name: string; designation?: string; email?: string; phone?: string; linkedin_url?: string },
  ) =>
    apiFetch(`/api/v1/crm/accounts/${encodeURIComponent(accountId)}/contacts`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  generatePortalMagicLink: (accountName: string) =>
    apiFetch<{ token: string; portal_path: string; expires_at: string }>('/api/v1/crm/client-portal/magic-link', {
      method: 'POST',
      body: JSON.stringify({ account_name: accountName, expires_days: 14 }),
    }),
  createInteractionFollowup: (
    interactionId: string,
    payload: { title?: string; assignee_name?: string; priority?: 'High' | 'Medium' | 'Low' } = {},
  ) =>
    apiFetch<{ task_code: string; already_exists: boolean }>(
      `/api/v1/crm/interactions/${encodeURIComponent(interactionId)}/followup-task`,
      { method: 'POST', body: JSON.stringify(payload) },
    ),
  sweepCrmAlerts: () =>
    apiFetch<{ stale_deals_count: number; expiring_contracts_count: number }>('/api/v1/crm/alerts/sweep', {
      method: 'POST',
    }),
  createGrant: (payload: {
    name: string;
    scheme_code?: string;
    sanctioned_amount: number;
    company_match_pct?: number;
  }) =>
    apiFetch('/api/v1/compliance/grants', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  createKnowledgePartner: (payload: {
    partner_name: string;
    partner_type: string;
    contact_person: string;
    validity: string;
    bank_account_number: string;
    ifsc_code: string;
    cancelled_cheque_uploaded: boolean;
    cancelled_cheque_ref: string;
  }) =>
    apiFetch('/api/v1/compliance/partners', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateTrancheArtifacts: (
    trancheId: string,
    payload: { uc_uploaded: boolean; soe_uploaded: boolean; audit_report_uploaded: boolean },
  ) =>
    apiFetch(`/api/v1/compliance/tranches/${encodeURIComponent(trancheId)}/artifacts`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  dispatchTranche: (
    trancheId: string,
    payload: {
      tracking_id: string;
      status?: string;
      uc_uploaded?: boolean;
      soe_uploaded?: boolean;
      audit_report_uploaded?: boolean;
    },
  ) =>
    apiFetch(`/api/v1/compliance/tranches/${encodeURIComponent(trancheId)}/dispatch`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateObligation: (obligationId: string, payload: { status: string; srn_arn?: string }) =>
    apiFetch(`/api/v1/compliance/obligations/${encodeURIComponent(obligationId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  uploadVaultFile: (
    docId: string,
    payload: { filename: string; content_base64: string; content_type: string },
  ) =>
    apiFetch(`/api/v1/compliance/vault/${encodeURIComponent(docId)}/upload`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  generateVaultShareLink: (docId: string, fileId?: string, recipient = 'External CA / Auditor') =>
    apiFetch<{ folder: string; presigned_url: string; watermarked_download_path: string; expires_in_seconds: number }>(
      `/api/v1/compliance/vault/${encodeURIComponent(docId)}/presigned-url?${new URLSearchParams({
        ...(fileId ? { file_id: fileId } : {}),
        recipient,
      }).toString()}`,
    ),
  assignHardwareAsset: (assetId: string, payload: { holder_name: string; condition_notes?: string }) =>
    apiFetch(`/api/v1/infra/hardware/${encodeURIComponent(assetId)}/assign`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  returnHardwareAsset: (assetId: string) =>
    apiFetch(`/api/v1/infra/hardware/${encodeURIComponent(assetId)}/return`, {
      method: 'POST',
    }),
  downloadAssetHandoverPdf: (assetId: string) =>
    apiFetchBlob(`/api/v1/infra/hardware/${encodeURIComponent(assetId)}/handover-pdf`),
  rotateSecret: (secretId: string) =>
    apiFetch(`/api/v1/infra/secrets/${encodeURIComponent(secretId)}/rotate`, {
      method: 'POST',
    }),
  syncCloudCosts: () =>
    apiFetch<{ total_cloud_inr: string; total_saas_inr: string }>('/api/v1/infra/cloud/sync', {
      method: 'POST',
      body: JSON.stringify({}),
    }),
  createIncident: (payload: {
    service_name: string;
    severity: 'Critical' | 'High' | 'Medium' | 'Low';
    mttr_label: string;
    root_cause: string;
    timeline_notes: string;
    action_items: string;
    status: 'Investigating' | 'Mitigated' | 'Resolved';
  }) =>
    apiFetch<{ code: string }>('/api/v1/infra/incidents', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateIncident: (
    incidentId: string,
    payload: {
      severity?: 'Critical' | 'High' | 'Medium' | 'Low';
      mttr_label?: string;
      root_cause?: string;
      timeline_notes?: string;
      action_items?: string;
      status?: 'Investigating' | 'Mitigated' | 'Resolved';
    },
  ) =>
    apiFetch(`/api/v1/infra/incidents/${encodeURIComponent(incidentId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  searchWiki: (q: string) =>
    apiFetch<{ id: string; slug: string; section: string; title: string; version_num: number; meta_label: string; body: string; code_snippet: string }[]>(
      `/api/v1/kb/wiki?${new URLSearchParams({ q }).toString()}`,
    ),
  createWikiPage: (payload: {
    slug: string;
    section: string;
    title: string;
    body: string;
    code_snippet: string;
    change_summary?: string;
  }) =>
    apiFetch('/api/v1/kb/wiki', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateWikiPage: (
    slugOrId: string,
    payload: { section?: string; title?: string; body?: string; code_snippet?: string; change_summary?: string },
  ) =>
    apiFetch(`/api/v1/kb/wiki/${encodeURIComponent(slugOrId)}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  fetchWikiRevisions: (slugOrId: string) =>
    apiFetch<WikiRevisionItem[]>(`/api/v1/kb/wiki/${encodeURIComponent(slugOrId)}/revisions`),
  fetchWikiDiff: (slugOrId: string, fromVersion?: number, toVersion?: number) => {
    const qs = new URLSearchParams();
    if (fromVersion !== undefined) qs.set('from_version', String(fromVersion));
    if (toVersion !== undefined) qs.set('to_version', String(toVersion));
    return apiFetch<WikiDiffResult>(`/api/v1/kb/wiki/${encodeURIComponent(slugOrId)}/diff?${qs.toString()}`);
  },
  createSop: (payload: { title: string; department: string; department_steps: string; content_markdown: string }) =>
    apiFetch('/api/v1/kb/sops', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  confirmSopRead: (sopId: string) =>
    apiFetch(`/api/v1/kb/sops/${encodeURIComponent(sopId)}/confirm-read`, {
      method: 'POST',
    }),
  createAdr: (payload: {
    code: string;
    title: string;
    status: string;
    date_label: string;
    author: string;
    context_md: string;
    decision_md: string;
    consequences_md: string;
  }) =>
    apiFetch('/api/v1/kb/adrs', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateAdr: (
    adrId: string,
    payload: { title?: string; status?: string; context_md?: string; decision_md?: string; consequences_md?: string },
  ) =>
    apiFetch(`/api/v1/kb/adrs/${encodeURIComponent(adrId)}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  createMom: (payload: {
    meeting_title: string;
    attendees: string;
    agenda_notes: string;
    actions: { action_text: string; owner_name: string; done: boolean }[];
  }) =>
    apiFetch('/api/v1/kb/mom', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateMom: (actionId: string, payload: { done?: boolean; action_text?: string; owner_name?: string }) =>
    apiFetch(`/api/v1/kb/mom/${encodeURIComponent(actionId)}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  convertMomToTask: (actionId: string) =>
    apiFetch<{ task_code: string; already_converted?: boolean }>(
      `/api/v1/kb/mom/${encodeURIComponent(actionId)}/convert-task`,
      { method: 'POST' },
    ),
  downloadBrandAsset: (assetId: string) =>
    apiFetchBlob(`/api/v1/kb/brand-assets/${encodeURIComponent(assetId)}/download`),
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
  submitScorecard: (
    applicantId: string,
    payload: {
      technical_score: number;
      problem_solving_score: number;
      communication_score: number;
      recommendation: 'Strong Hire' | 'Hire' | 'Hold' | 'No Hire';
      notes: string;
    },
  ) =>
    apiFetch(`/api/v1/internships/applicants/${applicantId}/scorecards`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  convertApplicant: (
    applicantId: string,
    payload: { track?: string; monthly_stipend?: number } = {},
  ) =>
    apiFetch<{ user_email: string; intern: { id: string; status: string } }>(
      `/api/v1/internships/applicants/${applicantId}/convert`,
      { method: 'POST', body: JSON.stringify(payload) },
    ),
  updateInternOnboarding: (
    internId: string,
    payload: { github_handle: string; noc_uploaded: boolean; noc_document_key?: string },
  ) =>
    apiFetch(`/api/v1/internships/roster/${internId}/onboarding`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  esignInternDocs: (internId: string) =>
    apiFetch(`/api/v1/internships/roster/${internId}/esign`, {
      method: 'POST',
      body: JSON.stringify({ offer_letter_signed: true, nda_signed: true }),
    }),
  activateIntern: (internId: string) =>
    apiFetch<{ id: string; status: string }>(`/api/v1/internships/roster/${internId}/activate`, {
      method: 'POST',
    }),
  submitMentorReview: (payload: {
    intern_name: string;
    code_quality: number;
    punctuality: number;
    problem_solving: number;
    ownership: number;
    notes: string;
  }) =>
    apiFetch<{ ppo_score_pct: number; eligibility: string }>('/api/v1/internships/reviews', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  downloadInternPdf: (internId: string, kind: 'offer-nda-pdf' | 'performance-report') =>
    apiFetchBlob(`/api/v1/internships/roster/${internId}/${kind}`),
  updateEmployeeKyc: (
    empId: string,
    payload: {
      department?: string;
      phone?: string;
      emergency_contact?: string;
      bank_account_number?: string;
      ifsc_code?: string;
      pan_number?: string;
      aadhaar_number?: string;
    },
  ) =>
    apiFetch(`/api/v1/hrms/directory/${empId}/kyc`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  updateOkrProgress: (
    okrId: string,
    payload: {
      progress_pct?: number;
      key_results?: { title: string; progress_pct: number }[];
      status?: string;
    },
  ) =>
    apiFetch(`/api/v1/hrms/okrs/${okrId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  submitAppraisal: (payload: {
    employee_name: string;
    period_label?: string;
    self_rating: number;
    self_notes: string;
    manager_rating?: number | null;
    manager_notes?: string;
    increment_pct?: number;
  }) =>
    apiFetch('/api/v1/hrms/appraisals', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  acknowledgePolicy: (payload: { policy_name: string; typed_signature: string }) =>
    apiFetch('/api/v1/hrms/policies/acknowledge', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  downloadRelievingLetterPdf: (personName: string) =>
    apiFetchBlob(`/api/v1/hrms/offboarding/${encodeURIComponent(personName)}/relieving-letter`),
  updateRbacCell: (role_name: string, module_id: number, access_level: AccessLevel) =>
    apiFetch('/api/v1/admin/rbac', {
      method: 'PUT',
      body: JSON.stringify({ role_name, module_id, access_level }),
    }),
  setup2fa: () =>
    apiFetch<{ secret: string; otpauth_uri: string; mfa_enabled: boolean }>('/api/v1/auth/2fa/setup', {
      method: 'POST',
    }),
  enable2fa: (code: string) =>
    apiFetch<{ mfa_enabled: boolean; email: string }>('/api/v1/auth/2fa/enable', {
      method: 'POST',
      body: JSON.stringify({ code }),
    }),
  verify2fa: (code: string) =>
    apiFetch<{ valid: boolean }>('/api/v1/auth/2fa/verify', {
      method: 'POST',
      body: JSON.stringify({ code }),
    }),
  disable2fa: (payload: { password: string; code?: string }) =>
    apiFetch<{ mfa_enabled: boolean }>('/api/v1/auth/2fa/disable', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  changePassword: (payload: { current_password: string; new_password: string }) =>
    apiFetch('/api/v1/auth/change-password', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  inviteUser: (payload: { full_name: string; email: string; role_name: string; temporary_password?: string }) =>
    apiFetch<{
      id: string;
      email: string;
      full_name: string;
      role_name: string;
      temporary_password: string;
      must_reset_password: boolean;
    }>('/api/v1/admin/users/invite', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  forceResetPassword: (userId: string, payload: { new_password?: string; revoke_sessions?: boolean } = {}) =>
    apiFetch<{
      user_id: string;
      email: string;
      temporary_password: string;
      must_reset_password: boolean;
      sessions_revoked: number;
    }>(`/api/v1/admin/users/${encodeURIComponent(userId)}/reset-password`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateUserStatus: (userId: string, status: 'Active' | 'Suspended' | 'Offboarded') =>
    apiFetch<{ id: string; status: string; sessions_revoked: number }>(
      `/api/v1/admin/users/${encodeURIComponent(userId)}/status`,
      {
        method: 'PATCH',
        body: JSON.stringify({ status }),
      },
    ),
  listSessions: (activeOnly = false) =>
    apiFetch<UserSessionItem[]>(`/api/v1/admin/sessions?active_only=${activeOnly}`),
  revokeSession: (sessionId: string) =>
    apiFetch<{ id: string; revoked: boolean }>(`/api/v1/admin/sessions/${encodeURIComponent(sessionId)}`, {
      method: 'DELETE',
    }),
  killUserSessions: (userId: string, payload: { deactivate_user?: boolean; reason?: string } = {}) =>
    apiFetch<{ revoked_count: number; status: string }>(
      `/api/v1/admin/users/${encodeURIComponent(userId)}/kill-sessions`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),
  createCustomRole: (payload: {
    name: string;
    display_name: string;
    description?: string;
    permissions: AccessLevel[];
  }) =>
    apiFetch<{ name: string; display_name: string; rbac_matrix: Record<string, AccessLevel[]> }>(
      '/api/v1/admin/roles',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),
  createAutomationRule: (payload: {
    name: string;
    trigger_event: string;
    condition_expr: string;
    action_expr: string;
  }) =>
    apiFetch('/api/v1/admin/rules', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateAutomationRule: (
    ruleId: string,
    payload: {
      name?: string;
      trigger_event?: string;
      condition_expr?: string;
      action_expr?: string;
      is_active?: boolean;
    },
  ) =>
    apiFetch(`/api/v1/admin/rules/${encodeURIComponent(ruleId)}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  deleteAutomationRule: (ruleId: string) =>
    apiFetch(`/api/v1/admin/rules/${encodeURIComponent(ruleId)}`, {
      method: 'DELETE',
    }),
  testWebhook: (payload: {
    provider: string;
    event_name: string;
    target_url?: string;
    payload?: Record<string, unknown>;
  }) =>
    apiFetch<{
      delivery_id: string;
      provider: string;
      event_name: string;
      mode: string;
      status: string;
      http_status: number;
      signature: string;
      latency_ms: number;
      payload_summary: string;
    }>('/api/v1/admin/webhooks/test', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  triggerBackup: () =>
    apiFetch<{
      id: string;
      engine: string;
      size_bytes: number;
      sha256_checksum: string;
      restore_verified: boolean;
      tables_verified: number;
      status: string;
    }>('/api/v1/admin/backups/trigger', {
      method: 'POST',
    }),
  fetchAuditLogs: (params: { module?: string; actor?: string; action?: string; q?: string } = {}) => {
    const sp = new URLSearchParams();
    if (params.module && params.module !== 'All') sp.set('module', params.module);
    if (params.actor) sp.set('actor', params.actor);
    if (params.action) sp.set('action', params.action);
    if (params.q) sp.set('q', params.q);
    return apiFetch<AuditLogDetailItem[]>(`/api/v1/admin/audit-logs?${sp.toString()}`);
  },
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

