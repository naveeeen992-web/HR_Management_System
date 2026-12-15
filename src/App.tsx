import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  apiMutations,
  checkBackendHealth,
  connectEventsSocket,
  fetchMeApi,
  getStoredToken,
  logoutApi,
  type ApiUser,
  type LoginResponse,
} from './api/client';
import { EMPTY_WORKSPACE, hydrateFromBackend, type WorkspaceData } from './api/hydrate';
import { BlockRenderer } from './components/BlockRenderer';
import { LoginPage } from './components/LoginPage';
import { CommandPalette, PolicySignatureModal, SlideOverDrawer, type CommandItem } from './components/Overlays';
import { PublicPortalView } from './components/PublicPortalView';
import { PublicVerifyView } from './components/PublicVerifyView';
import { MobileBottomNav, Sidebar, TopHeader, type PopoverId } from './components/Shell';
import { MODULES, ROLE_DASHBOARDS } from './data/modules';
import { getAccessLevel, INITIAL_ACCESS, ROLE_LABELS } from './data/rbac';
import type {
  AccessLevel,
  DateRangeFilter,
  DrawerState,
  KanbanCard,
  KanbanColumn,
  ModuleId,
  NotificationItem,
  RoleName,
  TableBlock,
} from './types/nuvamos';
import { formatInr } from './utils/format';

export default function App() {
  const [currentUser, setCurrentUser] = useState<ApiUser | null>(null);
  const [authReady, setAuthReady] = useState(false);
  const [moduleId, setModuleId] = useState<ModuleId>(1);
  const [tabIndex, setTabIndex] = useState(0);
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [activePopover, setActivePopover] = useState<PopoverId>(null);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [drawer, setDrawer] = useState<DrawerState | null>(null);
  const [toastMsg, setToastMsg] = useState<string | null>(null);
  const [workspace, setWorkspace] = useState<WorkspaceData>(EMPTY_WORKSPACE);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [rbacMatrix, setRbacMatrix] = useState<Record<string, AccessLevel[]>>(INITIAL_ACCESS);
  const [kanbanOverrides, setKanbanOverrides] = useState<Record<string, KanbanColumn[]>>({});
  const [tableOverrides, setTableOverrides] = useState<Record<string, string[][]>>({});
  const [checklistState, setChecklistState] = useState<Record<string, boolean[]>>({});
  const [timerSeconds, setTimerSeconds] = useState(0);
  const [timerRunning, setTimerRunning] = useState(false);
  const [apiConnected, setApiConnected] = useState(false);
  const [dateRange, setDateRange] = useState<DateRangeFilter>('MTD');
  const [policyModalOpen, setPolicyModalOpen] = useState(false);
  const [policyDismissed, setPolicyDismissed] = useState(false);
  const [verifyCode, setVerifyCode] = useState<string | null>(() => {
    const match = window.location.pathname.match(/^\/verify\/([^/]+)/i);
    if (match?.[1]) return decodeURIComponent(match[1]);
    const param = new URLSearchParams(window.location.search).get('verify');
    return param || null;
  });
  const [portalToken, setPortalToken] = useState<string | null>(() => {
    const match = window.location.pathname.match(/^\/portal\/([^/]+)/i);
    if (match?.[1]) return decodeURIComponent(match[1]);
    const param = new URLSearchParams(window.location.search).get('portal');
    return param || null;
  });

  const mainRef = useRef<HTMLElement>(null);
  const toastTimerRef = useRef<number | null>(null);

  const showToast = useCallback((msg: string) => {
    setToastMsg(msg);
    if (toastTimerRef.current) window.clearTimeout(toastTimerRef.current);
    toastTimerRef.current = window.setTimeout(() => setToastMsg(null), 2600);
  }, []);

  const syncFromApi = useCallback(
    async (rangeOverride?: DateRangeFilter) => {
      const ws = await hydrateFromBackend(rangeOverride ?? dateRange);
      setWorkspace(ws);
      setTableOverrides({});
      setKanbanOverrides({});
      setNotifications(ws.notifications);
      if (ws.rbacMatrix && Object.keys(ws.rbacMatrix).length > 0) {
        setRbacMatrix((prev) => ({ ...prev, ...ws.rbacMatrix }));
      }
    if ((ws.policiesPending?.length ?? 0) === 0) {
      setPolicyModalOpen(false);
      setPolicyDismissed(false);
    }
  }, [dateRange]);

  useEffect(() => {
    if (apiConnected && (workspace.policiesPending?.length ?? 0) > 0 && !policyDismissed) {
      setPolicyModalOpen(true);
    }
  }, [apiConnected, workspace.policiesPending, policyDismissed]);

  const applyAuthenticatedSession = useCallback(
    async (auth: LoginResponse) => {
      setCurrentUser(auth.user);
      setRbacMatrix(auth.rbac_matrix);
      setApiConnected(true);
      setModuleId(1);
      setTabIndex(0);
      setActivePopover(null);
      await syncFromApi();
      showToast(`Signed in as ${auth.user.full_name} (${ROLE_LABELS[auth.user.role_name]})`);
    },
    [syncFromApi, showToast],
  );

  // Restore existing authenticated session if token is still valid.
  useEffect(() => {
    let active = true;
    (async () => {
      const token = getStoredToken();
      if (!token) {
        if (active) setAuthReady(true);
        return;
      }
      const alive = await checkBackendHealth();
      if (!alive) {
        if (active) setAuthReady(true);
        return;
      }
      try {
        const me = await fetchMeApi();
        if (!active) return;
        setCurrentUser(me.user);
        setRbacMatrix(me.rbac_matrix);
        setApiConnected(true);
        await syncFromApi();
      } catch {
        // Invalid or expired session -> show login page
      } finally {
        if (active) setAuthReady(true);
      }
    })();
    return () => {
      active = false;
    };
  }, [syncFromApi]);

  useEffect(() => {
    if (!apiConnected || !currentUser) return;
    const disconnect = connectEventsSocket((ev) => {
      showToast(`Live event: ${ev.type}`);
      syncFromApi().catch(() => {});
    });
    return disconnect;
  }, [apiConnected, currentUser, showToast, syncFromApi]);

  useEffect(() => {
    if (!timerRunning) return;
    const id = window.setInterval(() => setTimerSeconds((s) => s + 1), 1000);
    return () => window.clearInterval(id);
  }, [timerRunning]);

  const role: RoleName = currentUser?.role_name ?? 'Intern';

  const navigate = useCallback((nextModId: ModuleId, nextTab = 0) => {
    setModuleId(nextModId);
    setTabIndex(nextTab);
    setMobileOpen(false);
    setActivePopover(null);
    if (mainRef.current) mainRef.current.scrollTop = 0;
  }, []);

  const currentModule = useMemo(
    () => MODULES.find((m) => m.id === moduleId) ?? MODULES[0],
    [moduleId],
  );

  const currentAccess = getAccessLevel(rbacMatrix, role, currentModule.id);

  useEffect(() => {
    if (currentUser && currentModule.id !== 1 && currentAccess === 'N') {
      setModuleId(1);
      setTabIndex(0);
    }
  }, [currentUser, currentModule.id, currentAccess]);

  const tabs = useMemo(() => {
    if (currentModule.id === 1 && role !== 'Founder') {
      return ROLE_DASHBOARDS[role];
    }
    return currentModule.tabs;
  }, [currentModule, role]);

  const safeTabIndex = tabIndex < tabs.length ? tabIndex : 0;
  const activeTab = tabs[safeTabIndex];

  const openForm = useCallback((formTitle: string) => {
    setActivePopover(null);
    setDrawer({
      open: true,
      title: formTitle,
      type: 'form',
      formTitle,
    });
  }, []);

  const commands = useMemo<CommandItem[]>(() => {
    const list: CommandItem[] = [];
    for (const m of MODULES) {
      if (m.id !== 1 && getAccessLevel(rbacMatrix, role, m.id) === 'N') continue;
      m.tabs.forEach((t, idx) => {
        list.push({
          label: `${m.name} › ${t.title}`,
          category: 'Go to',
          action: () => navigate(m.id, idx),
        });
      });
    }
    for (const qc of ['New Task', 'Log Expense', 'Create Invoice', 'New Lead', 'Add Intern', 'Apply Leave']) {
      list.push({ label: qc, category: 'Quick create', action: () => openForm(qc) });
    }
    return list;
  }, [rbacMatrix, role, navigate, openForm]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setPaletteOpen(true);
        setActivePopover(null);
      } else if (e.key === 'Escape') {
        setPaletteOpen(false);
        setDrawer((prev) => (prev ? { ...prev, open: false } : null));
        setActivePopover(null);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const toggleTheme = () => {
    const el = document.documentElement;
    el.dataset.theme = el.dataset.theme === 'dark' ? 'light' : 'dark';
    setActivePopover(null);
  };

  const toggleBurger = () => {
    if (window.innerWidth <= 900) {
      setMobileOpen((v) => !v);
    } else {
      setCollapsed((v) => !v);
    }
  };

  const handleLogout = async () => {
    setActivePopover(null);
    setDrawer(null);
    await logoutApi();
    setCurrentUser(null);
    setApiConnected(false);
    setWorkspace(EMPTY_WORKSPACE);
    setNotifications([]);
    setTableOverrides({});
    setKanbanOverrides({});
    setModuleId(1);
    setTabIndex(0);
  };

  const handleRowClick = (block: TableBlock, row: string[], rowIndex: number) => {
    setActivePopover(null);
    const isApproval = block.id === 'approvals-main' || block.id === 'ops-approvals';
    const isInvoice = block.id === 'invoices-ledger' || block.id === 'fin-invoices' || block.id === 'overdue-invoices';
    const isPayslip = block.id === 'payroll-breakdown';
    const isMilestone = block.id === 'milestone-risk';
    const isCr = block.id === 'cr-log';
    const isBug = block.id === 'bug-triage';
    const isRelease = block.id === 'release-log';
    const isIntern = block.id === 'intern-roster';
    const isCert = block.id === 'cert-queue';
    const isAppraisal = block.id === 'appraisal-review';
    const isCrmAccount = block.id === 'crm-accounts';
    const isQuote = block.id === 'quote-history';
    const isObligation = block.id === 'statutory-filings' || block.id === 'statutory-countdown';
    const isTranche = block.id === 'courier-tracking';
    const isAsset = block.id === 'asset-inventory';
    const isIncident = block.id === 'post-mortems';
    const isSecret = block.id === 'secrets-meta';
    const isAdr = block.id === 'adr-log';
    const isUserDir = block.id === 'user-directory';
    const isAuditRow = block.id === 'audit-stream' || block.id === 'auditor-trail';
    let itemId = isApproval ? workspace.approvalIds[rowIndex] : undefined;
    if (isInvoice) {
      const ledgerIdx = (workspace.tables['invoices-ledger'] ?? []).findIndex((r) => r[0] === row[0]);
      itemId = ledgerIdx >= 0 ? workspace.invoiceIds[ledgerIdx] : workspace.invoiceIds[rowIndex];
    } else if (isPayslip) {
      itemId = workspace.payslipIds[rowIndex];
    } else if (isMilestone) {
      itemId = workspace.milestoneIds[rowIndex];
    } else if (isCr) {
      itemId = workspace.changeRequestIds[rowIndex];
    } else if (isBug) {
      itemId = workspace.bugIds[rowIndex];
    } else if (isRelease) {
      itemId = workspace.releaseIds[rowIndex];
    } else if (isIntern) {
      itemId = workspace.internIds[rowIndex];
    } else if (isAppraisal) {
      itemId = workspace.appraisalIds[rowIndex];
    } else if (isCrmAccount) {
      itemId = workspace.crmAccountIds?.[rowIndex];
    } else if (isQuote) {
      itemId = workspace.quotationIds?.[rowIndex];
    } else if (isObligation) {
      itemId = workspace.obligationIds?.[rowIndex];
    } else if (isTranche) {
      itemId = workspace.trancheIds?.[rowIndex];
    } else if (isAsset) {
      itemId = workspace.assetIds?.[rowIndex];
    } else if (isIncident) {
      itemId = workspace.incidentIds?.[rowIndex];
    } else if (isSecret) {
      itemId = workspace.secretIds?.[rowIndex];
    } else if (isAdr) {
      itemId = workspace.adrIds?.[rowIndex];
    }
    if (isUserDir) {
      const targetUser = (workspace.adminUsers ?? []).find((u) => u.full_name === row[0]);
      setDrawer({
        open: true,
        title: `${row[0]} · Identity & Session Control`,
        type: 'detail',
        kv: block.columns.map((col, idx) => ({ label: col, value: row[idx] ?? '—' })),
        adminKind: 'user',
        adminUser: targetUser,
      });
      return;
    }
    if (isAuditRow && workspace.auditIds?.[rowIndex]) {
      const aId = workspace.auditIds[rowIndex];
      const auditDet = workspace.auditDetails?.[aId];
      if (auditDet) {
        setDrawer({
          open: true,
          title: `${auditDet.action} · ${auditDet.entity_id}`,
          type: 'row',
          kv: block.columns.map((col, idx) => ({ label: col, value: row[idx] ?? '—' })),
          rowMode: 'audit',
          auditActor: auditDet.actor_name,
          auditDetail: auditDet,
        });
        return;
      }
    }
    const detail = isApproval && itemId ? workspace.approvalDetails?.[itemId] : undefined;
    const isDelivery = block.id === 'delivery-rag' || block.id === 'milestone-risk';
    const projectKind = isMilestone ? 'milestone' : isCr ? 'cr' : isBug ? 'bug' : isRelease ? 'release' : undefined;
    const internDetail = isIntern && itemId ? workspace.internDetails?.[itemId] : undefined;
    const client360 = isCrmAccount && itemId ? workspace.crmAccountDetails?.[itemId] : undefined;
    const assetDetail = isAsset && itemId ? workspace.assetDetails?.[itemId] : undefined;
    const incidentDetail = isIncident && itemId ? workspace.incidentDetails?.[itemId] : undefined;
    const adrDetail = isAdr && itemId ? workspace.adrDetails?.[itemId] : undefined;
    const obligationDetail =
      isObligation
        ? (itemId ? workspace.obligationDetails?.[itemId] : undefined) ??
          Object.values(workspace.obligationDetails ?? {}).find((o) => o.form_name === row[0])
        : undefined;
    const trancheDetail =
      isTranche
        ? (itemId ? workspace.trancheDetails?.[itemId] : undefined) ??
          Object.values(workspace.trancheDetails ?? {}).find((t) => t.tranche_label === row[0])
        : undefined;
    const appraisalDetail = isAppraisal
      ? (itemId ? workspace.appraisalDetails?.[itemId] : undefined) ??
        Object.values(workspace.appraisalDetails ?? {}).find((a) => a.employee_name === row[0])
      : undefined;
    setDrawer({
      open: true,
      title: client360 ? `${client360.name} · Client 360°` : row[0],
      type: 'row',
      kv: block.columns.map((col, idx) => ({ label: col, value: row[idx] ?? '—' })),
      rowMode: block.mode,
      auditActor: row[1],
      tableId: block.id,
      rowIndex,
      entityId: itemId,
      auditTrail: detail?.audit_trail,
      comments: detail?.comments,
      canEscalate: isDelivery && (role === 'Founder' || role === 'Admin' || role === 'Operations' || role === 'Tech Lead'),
      escalationEntityType: block.id === 'milestone-risk' ? 'milestone' : 'project',
      escalationProject: block.id === 'milestone-risk' ? (row[1] ?? row[0]) : row[0],
      financeKind: isInvoice ? 'invoice' : isPayslip ? 'payslip' : undefined,
      projectKind,
      internKind: isIntern ? 'intern' : isCert ? 'cert' : undefined,
      internDetail,
      certCode: isCert ? row[0] : undefined,
      hrmsKind: isAppraisal ? 'appraisal' : undefined,
      appraisalDetail,
      crmKind: isCrmAccount ? 'client360' : isQuote ? 'quote' : undefined,
      client360,
      compKind: isObligation ? 'obligation' : isTranche ? 'tranche' : undefined,
      obligationDetail,
      trancheDetail,
      infraKind: isAsset ? 'asset' : isIncident ? 'incident' : isSecret ? 'secret' : undefined,
      assetDetail,
      incidentDetail,
      kbKind: isAdr ? 'adr' : undefined,
      adrDetail,
    });
  };

  const handleKanbanCardClick = (card: KanbanCard, colName: string) => {
    setActivePopover(null);
    if (workspace.scorecardsByApplicant && card.id && (currentModule.id === 4 || workspace.kanbans['ats-w26']?.some((c) => c.cards.some((x) => x.id === card.id)))) {
      const applicantExists = workspace.kanbans['ats-w26']?.some((c) => c.cards.some((x) => x.id === card.id));
      if (applicantExists) {
        setDrawer({
          open: true,
          title: card.title,
          type: 'detail',
          kv: [
            { label: 'Pipeline Stage', value: colName },
            { label: 'Track / College', value: card.meta || '—' },
          ],
          entityId: card.id,
          internKind: 'applicant',
          scorecards: workspace.scorecardsByApplicant[card.id] ?? [],
        });
        return;
      }
    }
    const td = workspace.taskDetails?.[card.id];
    if (td) {
      setDrawer({
        open: true,
        title: `${td.code} · ${td.title}`,
        type: 'detail',
        kv: [
          { label: 'Stage', value: colName },
          { label: 'Type / Priority', value: `${td.task_type} · ${td.priority}` },
          { label: 'Story Points', value: `${td.story_points} pts` },
          { label: 'Assignee', value: td.assignee_name },
        ],
        projectKind: 'task',
        taskCode: td.code,
        taskPrUrl: td.pr_url,
        comments: td.comments,
      });
      return;
    }
    const dealItem = workspace.dealDetails?.[card.id];
    if (dealItem) {
      setDrawer({
        open: true,
        title: `${dealItem.title} · Pipeline Deal`,
        type: 'detail',
        entityId: dealItem.id,
        crmKind: 'deal',
        dealDetail: dealItem,
        kv: [
          { label: 'Account', value: dealItem.account_name },
          { label: 'Stage', value: colName },
          { label: 'Estimated Value', value: formatInr(dealItem.value_inr) },
          { label: 'Lead Source', value: dealItem.source },
          { label: 'Weighted Pipeline', value: formatInr((dealItem.value_inr * dealItem.probability_pct) / 100) },
        ],
      });
      return;
    }
    handleCardDetail(card.title, card.meta, colName);
  };

  const handleCardDetail = (title: string, subtitle?: string, detail?: string) => {
    setActivePopover(null);
    const emp360 = workspace.employeeDetails?.find((e) => e.full_name === title);
    if (emp360) {
      setDrawer({
        open: true,
        title: `${emp360.full_name} · Employee 360°`,
        type: 'detail',
        entityId: emp360.id,
        hrmsKind: 'employee360',
        employee360: emp360,
        kv: [
          { label: 'Role', value: emp360.title },
          { label: 'Department', value: emp360.department },
          { label: 'Reports To', value: emp360.reports_to || '—' },
          { label: 'Location', value: emp360.location },
          { label: 'Phone', value: emp360.phone || '—' },
          { label: 'Emergency Contact', value: emp360.emergency_contact || '—' },
          { label: 'PAN (Masked)', value: emp360.pan_masked || 'Not verified' },
          { label: 'Aadhaar (Masked)', value: emp360.aadhaar_masked || 'Not verified' },
          { label: 'Bank Account', value: `${emp360.bank_account_masked} (${emp360.ifsc_code || '—'})` },
        ],
      });
      return;
    }
    const vaultFolder = Object.values(workspace.vaultDetails ?? {}).find((v) => v.folder_name === title);
    if (vaultFolder) {
      setDrawer({
        open: true,
        title: `${vaultFolder.folder_name} · Encrypted Legal Vault`,
        type: 'detail',
        entityId: vaultFolder.id,
        compKind: 'vault',
        vaultDetail: vaultFolder,
        kv: [
          { label: 'Folder Scope', value: vaultFolder.description },
          { label: 'Encrypted Files', value: `${vaultFolder.file_count} objects` },
          { label: 'Encryption', value: 'AES/HMAC Vault + OCI S3 Pre-signed' },
        ],
      });
      return;
    }
    const isGrantPack = title === 'Statement of Expenditure' || title === 'Utilization Certificate';
    const isGstPack = title === 'CA Export Pack';
    setDrawer({
      open: true,
      title,
      type: 'detail',
      kv: [
        { label: 'Summary', value: subtitle || '—' },
        { label: 'Stage / detail', value: detail || '—' },
        { label: 'Owner', value: currentUser?.full_name ?? 'Owner' },
      ],
      financeKind: isGrantPack || isGstPack ? 'export' : undefined,
      exportPackKey: isGrantPack ? 'grant-csv' : isGstPack ? 'gst-pack' : undefined,
    });
  };

  const handleMoveCard = async (
    boardId: string,
    cardId: string,
    fromCol: string,
    toCol: string,
  ) => {
    setKanbanOverrides((prev) => {
      const baseCols = prev[boardId] ?? workspace.kanbans[boardId] ?? [];
      const cols = baseCols.map((c) => ({ ...c, cards: [...c.cards] }));
      const source = cols.find((c) => c.name === fromCol);
      const target = cols.find((c) => c.name === toCol);
      if (!source || !target) return prev;
      const cardIdx = source.cards.findIndex((c) => c.id === cardId);
      if (cardIdx === -1) return prev;
      const [moved] = source.cards.splice(cardIdx, 1);
      target.cards.push(moved);
      return { ...prev, [boardId]: cols };
    });

    if (apiConnected) {
      try {
        if (boardId === 'sprint-24') {
          await apiMutations.moveTaskStage(cardId, toCol);
        } else if (boardId === 'crm-pipeline') {
          const res = await apiMutations.moveDealStage(cardId, toCol);
          if (res.provisioned?.invoice_number) {
            showToast(`Deal Won → Project & ${res.provisioned.invoice_number} provisioned!`);
            await syncFromApi();
            return;
          }
        } else if (boardId === 'ats-w26') {
          await apiMutations.moveApplicantStage(cardId, toCol);
        }
        await syncFromApi();
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Sync failed');
        return;
      }
    }
    showToast(`Card moved to ${toCol} · notified`);
  };

  const handleApproveAction = async (
    tableId: string,
    rowIndex: number,
    status: 'Approved' | 'Rejected',
  ) => {
    if (
      apiConnected &&
      (tableId === 'approvals-main' || tableId === 'ops-approvals') &&
      workspace.approvalIds[rowIndex]
    ) {
      try {
        await apiMutations.decideApproval(workspace.approvalIds[rowIndex], status);
        await syncFromApi();
        showToast(status === 'Approved' ? 'Approved · audit trail stamped' : 'Rejected');
        return;
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Approval failed');
        return;
      }
    }
    if (apiConnected && tableId === 'vendor-bills' && workspace.vendorBillIds[rowIndex]) {
      try {
        await apiMutations.decideExpense(workspace.vendorBillIds[rowIndex], status);
        await syncFromApi();
        showToast(status === 'Approved' ? 'Vendor bill approved' : 'Vendor bill rejected');
        return;
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Approval failed');
        return;
      }
    }
    showToast('Permission required or offline');
  };

  const handleCreateSubmit = async (
    formType: string,
    title: string,
    costCenter: string,
    amountOrDate: string,
  ) => {
    setDrawer((prev) => (prev ? { ...prev, open: false } : null));
    if (apiConnected) {
      try {
        const numericVal = Number(amountOrDate.replace(/[^\d.]/g, '')) || 5000;
        if (formType === 'New Task') {
          await apiMutations.createTask({ title });
        } else if (formType === 'Log Expense') {
          await apiMutations.submitExpense({
            category: title,
            cost_center: costCenter,
            amount: numericVal,
          });
        } else if (formType === 'Create Invoice') {
          await apiMutations.createInvoice({
            invoice_number: `INV-2026-${Math.floor(150 + Math.random() * 800)}`,
            client_name: title,
            supply_type: 'INTRA',
            items: [{ description: costCenter, qty: 1, rate: numericVal }],
          });
        } else if (formType === 'New Lead') {
          await apiMutations.createDeal({ title, account_name: title, value_inr: numericVal });
        } else if (formType === 'Add Intern') {
          await apiMutations.createApplicant({
            full_name: title,
            college_track: amountOrDate || `${costCenter} · Full-Stack`,
          });
        } else if (formType === 'Apply Leave') {
          await apiMutations.applyLeave({
            leave_type: 'Casual',
            days: 1,
            date_label: amountOrDate || 'Dec 18',
          });
        }
        await syncFromApi();
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Save failed');
        return;
      }
    }
    showToast(
      `${formType}: "${title}" created (${costCenter}${amountOrDate ? ` · ${amountOrDate}` : ''})`,
    );
  };

  const handleSaveCalculator = async (payload: {
    mode: 'q' | 'i';
    interState: boolean;
    subtotal: number;
    total: number;
    clientName?: string;
    clientGstin?: string;
    dueDate?: string;
    lines: { description: string; sac_code?: string; qty: number; rate: number }[];
  }) => {
    if (apiConnected) {
      try {
        if (payload.mode === 'i') {
          const invNum = `INV-2026-${Math.floor(150 + Math.random() * 800)}`;
          await apiMutations.createInvoice({
            invoice_number: invNum,
            client_name: payload.clientName?.trim() || 'Client Invoice',
            client_gstin: payload.clientGstin?.trim() || '',
            due_date: payload.dueDate?.trim() || 'Jan 15',
            supply_type: payload.interState ? 'INTER' : 'INTRA',
            items: payload.lines,
          });
          await syncFromApi();
          showToast(`Issued ${invNum} (${formatInr(payload.total)} incl. GST)`);
          return;
        }
        const qCode = `Q-2026-${Math.floor(32 + Math.random() * 60)} v1`;
        await apiMutations.createQuotation({
          quote_code: qCode,
          client_name: payload.clientName?.trim() || 'Client Proposal',
          subtotal_inr: payload.subtotal,
          supply_type: payload.interState ? 'INTER' : 'INTRA',
          items: payload.lines,
        });
        await syncFromApi();
        showToast(`Saved ${qCode} (${formatInr(payload.total)} incl. GST)`);
        return;
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Save failed');
        return;
      }
    }
    showToast('Database connection required');
  };

  const handleToggleChecklist = (
    id: string,
    index: number,
    total: number,
    initialDone: number,
  ) => {
    setChecklistState((prev) => {
      const current = prev[id] ?? Array.from({ length: total }, (_, i) => i < initialDone);
      const next = current.map((val, i) => (i === index ? !val : val));
      return { ...prev, [id]: next };
    });
  };

  const handleCycleRbac = async (targetRole: string, moduleIdx: number, next: AccessLevel) => {
    setRbacMatrix((prev) => {
      const updated = [...(prev[targetRole] ?? Array(10).fill('N'))];
      updated[moduleIdx] = next;
      return { ...prev, [targetRole]: updated };
    });
    if (apiConnected) {
      try {
        await apiMutations.updateRbacCell(targetRole, moduleIdx + 1, next);
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'RBAC update failed');
        return;
      }
    }
    showToast(`Updated ${targetRole} permission`);
  };

  if (portalToken) {
    return (
      <PublicPortalView
        token={portalToken}
        onBackToApp={() => {
          window.history.pushState({}, '', '/');
          setPortalToken(null);
        }}
      />
    );
  }

  if (verifyCode) {
    return (
      <PublicVerifyView
        certCode={verifyCode}
        onBackToPortal={() => {
          window.history.pushState({}, '', '/');
          setVerifyCode(null);
        }}
      />
    );
  }

  if (!authReady) {
    return (
      <div style={{ display: 'grid', placeItems: 'center', height: '100%', color: 'var(--mu)' }}>
        Verifying session…
      </div>
    );
  }

  if (!currentUser) {
    return (
      <>
        <LoginPage onAuthenticated={applyAuthenticatedSession} onToggleTheme={toggleTheme} />
        {toastMsg && <div className="ts">{toastMsg}</div>}
      </>
    );
  }

  const pageHeading =
    currentModule.id === 1
      ? role === 'Founder'
        ? `Good morning, ${currentUser.full_name.split(' ')[0]}`
        : role === 'Admin'
          ? 'Command Center'
          : `${ROLE_LABELS[role]} workspace`
      : currentModule.name;

  const showOverlay = Boolean(drawer?.open || paletteOpen || policyModalOpen);

  return (
    <>
      <div className={`app${collapsed ? ' col' : ''}${mobileOpen ? ' mo' : ''}`}>
        <Sidebar
          role={role}
          activeModuleId={currentModule.id}
          rbacMatrix={rbacMatrix}
          onNavigate={(id) => navigate(id, 0)}
          onToggleCollapse={() => setCollapsed((v) => !v)}
        />

        <div className="mn">
          <TopHeader
            user={currentUser}
            moduleDef={currentModule}
            tabTitle={activeTab.title}
            activePopover={activePopover}
            notifications={notifications}
            apiConnected={apiConnected}
            onToggleBurger={toggleBurger}
            onOpenPalette={() => {
              setPaletteOpen(true);
              setActivePopover(null);
            }}
            onTogglePopover={(id) => setActivePopover((prev) => (prev === id ? null : id))}
            onToggleTheme={toggleTheme}
            onSyncBackend={() => {
              setActivePopover(null);
              syncFromApi()
                .then(() => showToast('Synced with PostgreSQL 16'))
                .catch(() => {});
            }}
            onOpenTwoFactor={() => {
              setActivePopover(null);
              setDrawer({
                open: true,
                title: 'TOTP 2FA Security & Enrollment',
                type: 'detail',
                adminKind: 'twoFactor',
                kv: [
                  { label: 'User', value: currentUser.full_name },
                  { label: '2FA Status', value: currentUser.mfa_enabled ? 'Enforced' : 'Not Enrolled' },
                ],
              });
            }}
            onLogout={handleLogout}
            onOpenForm={openForm}
            onNotificationClick={(n) => {
              setNotifications((prev) =>
                prev.map((item) => (item.id === n.id ? { ...item, read: true } : item)),
              );
              if (apiConnected) {
                apiMutations.markNotificationRead(n.id).catch(() => {});
              }
              if (getAccessLevel(rbacMatrix, role, n.moduleId) !== 'N') {
                navigate(n.moduleId, n.tabIndex);
              } else {
                setActivePopover(null);
                showToast('Module restricted for current role');
              }
            }}
          />

          <main
            className="ct"
            ref={mainRef}
            onClick={() => activePopover && setActivePopover(null)}
            onMouseMove={(e) => {
              const card = (e.target as HTMLElement).closest('.c') as HTMLElement | null;
              if (!card) return;
              const r = card.getBoundingClientRect();
              card.style.setProperty('--mx', `${e.clientX - r.left}px`);
              card.style.setProperty('--my', `${e.clientY - r.top}px`);
            }}
          >
            <div className="ph">
              <div>
                <h1>
                  {pageHeading}
                  {currentModule.id !== 1 && (currentAccess === 'R' || currentAccess === 'S') && (
                    <span className="lv">
                      {currentAccess === 'R' ? 'READ ONLY' : 'SELF SERVICE'}
                    </span>
                  )}
                </h1>
                <p>{currentModule.description} · {dateRange} (Dec 2026)</p>
              </div>
              <div className="ac">
                {role === 'Auditor' || role === 'Finance' ? (
                  <button
                    type="button"
                    className="sec"
                    onClick={() => {
                      const pack = {
                        exportedAt: new Date().toISOString(),
                        exportedBy: currentUser?.full_name ?? role,
                        watermark: `CONFIDENTIAL · ${role.toUpperCase()} EXPORT`,
                        dateRange,
                        kpis: workspace.kpis,
                        invoices: workspace.tables['invoices-ledger'] ?? [],
                        auditStream: workspace.tables['audit-stream'] ?? [],
                      };
                      const blob = new Blob([JSON.stringify(pack, null, 2)], { type: 'application/json' });
                      const url = URL.createObjectURL(blob);
                      const a = document.createElement('a');
                      a.href = url;
                      a.download = `peoplesync-${dateRange.toLowerCase()}-pack.json`;
                      a.click();
                      URL.revokeObjectURL(url);
                      showToast('Watermarked export pack downloaded');
                    }}
                  >
                    ⇩ Export pack
                  </button>
                ) : (
                  (['MTD', 'QTD', 'YTD'] as DateRangeFilter[]).map((rng) => (
                    <button
                      key={rng}
                      type="button"
                      className={dateRange === rng ? 'pb' : 'sec'}
                      style={{ padding: '7px 11px', fontSize: 12 }}
                      onClick={() => {
                        setDateRange(rng);
                        if (apiConnected) {
                          syncFromApi(rng)
                            .then(() => showToast(`Filter: ${rng} (live PostgreSQL)`))
                            .catch(() => {});
                        } else {
                          showToast(`Filter: ${rng}`);
                        }
                      }}
                    >
                      {rng}
                    </button>
                  ))
                )}
                {currentAccess !== 'R' && currentAccess !== 'N' && (
                  <button
                    type="button"
                    className="pb"
                    onClick={() => setActivePopover((prev) => (prev === 'qc' ? null : 'qc'))}
                  >
                    ＋ New
                  </button>
                )}
              </div>
            </div>

            <div className="tabs">
              {tabs.map((tab, idx) => (
                <button
                  key={tab.title}
                  type="button"
                  className={idx === safeTabIndex ? 'on' : ''}
                  onClick={() => navigate(currentModule.id, idx)}
                >
                  {tab.title}
                </button>
              ))}
            </div>

            <div className="gr">
              {activeTab.blocks.map((block, idx) => (
                <BlockRenderer
                  key={`${currentModule.id}-${safeTabIndex}-${idx}-${block.kind}`}
                  block={block}
                  workspace={workspace}
                  kanbanOverrides={kanbanOverrides}
                  tableOverrides={tableOverrides}
                  checklistState={checklistState}
                  rbacMatrix={rbacMatrix}
                  timerSeconds={timerSeconds}
                  timerRunning={timerRunning}
                  onRowClick={handleRowClick}
                  onMoveCard={handleMoveCard}
                  onCardClick={handleKanbanCardClick}
                  onGridCardClick={handleCardDetail}
                  onToggleChecklist={handleToggleChecklist}
                  onCycleRbac={handleCycleRbac}
                  onToggleTimer={(meta) => {
                    if (timerRunning && timerSeconds > 0 && apiConnected) {
                      const hrs = Math.max(0.25, Number((timerSeconds / 3600).toFixed(2)));
                      const code = meta?.taskCode ?? 'NOS-142';
                      apiMutations
                        .logTime({
                          task_code: code,
                          project_id: meta?.projectId,
                          hours: hrs,
                          billable: meta?.billable ?? true,
                        })
                        .then((r) => {
                          syncFromApi().catch(() => {});
                          showToast(
                            r.burn_alert
                              ? `Logged ${hrs}h to ${code} · ⚠ >80% hour burn alert!`
                              : `Logged ${hrs}h to ${code}`,
                          );
                        })
                        .catch(() => {});
                    }
                    setTimerRunning((r) => !r);
                  }}
                  onTestRule={(ruleIdArg) => {
                    const targetRuleId = ruleIdArg ?? workspace.firstRuleId;
                    if (apiConnected && targetRuleId) {
                      apiMutations
                        .testAutomationRule(targetRuleId)
                        .then((r) => {
                          syncFromApi().catch(() => {});
                          showToast(
                            `Dry run "${r.rule}": ${r.match_count} matched (${r.matched_entities.join(', ')})`,
                          );
                        })
                        .catch((err) => showToast(err instanceof Error ? err.message : 'Rule test failed'));
                    } else {
                      showToast('Dry run executed');
                    }
                  }}
                  onCreateRule={async (payload) => {
                    if (!apiConnected) return;
                    await apiMutations.createAutomationRule(payload);
                    await syncFromApi();
                    showToast(`Created automation rule "${payload.name}"`);
                  }}
                  onUpdateRule={async (ruleId, payload) => {
                    if (!apiConnected) return;
                    await apiMutations.updateAutomationRule(ruleId, payload);
                    await syncFromApi();
                    showToast('Saved automation rule updates');
                  }}
                  onDeleteRule={async (ruleId) => {
                    if (!apiConnected) return;
                    await apiMutations.deleteAutomationRule(ruleId);
                    await syncFromApi();
                    showToast('Deleted automation rule');
                  }}
                  onOpenCustomRoleModal={() =>
                    setDrawer({
                      open: true,
                      title: 'Custom Role Builder (RBAC)',
                      type: 'detail',
                      adminKind: 'customRole',
                      kv: [{ label: 'Module', value: 'Admin & Audit (M10)' }],
                    })
                  }
                  onOpenInviteUser={() =>
                    setDrawer({
                      open: true,
                      title: 'Invite User & Provision Credentials',
                      type: 'detail',
                      adminKind: 'invite',
                      kv: [{ label: 'Policy', value: 'Mandatory first-login password rotation' }],
                    })
                  }
                  onOpenActiveSessions={async () => {
                    const sessions = apiConnected ? await apiMutations.listSessions().catch(() => workspace.adminSessions ?? []) : workspace.adminSessions ?? [];
                    setDrawer({
                      open: true,
                      title: 'Active Sessions & Kill-Switch',
                      type: 'detail',
                      adminKind: 'sessions',
                      adminSessions: sessions,
                      kv: [{ label: 'Active Sessions', value: String(sessions.filter((s) => !s.revoked).length) }],
                    });
                  }}
                  onTestWebhook={async (payload) => {
                    if (!apiConnected) return;
                    const res = await apiMutations.testWebhook(payload);
                    await syncFromApi();
                    showToast(`Webhook ${res.provider}: ${res.status} (${res.latency_ms}ms)`);
                    return res;
                  }}
                  onTriggerBackup={async () => {
                    if (!apiConnected) return;
                    const res = await apiMutations.triggerBackup();
                    await syncFromApi();
                    showToast(`Backup ${res.status} · ${res.tables_verified} tables (${res.sha256_checksum.slice(0, 10)})`);
                  }}
                  onFilterAuditLogs={async (params) => {
                    if (!apiConnected) return;
                    return await apiMutations.fetchAuditLogs(params);
                  }}
                  onSelectAuditEntry={(entry) =>
                    setDrawer({
                      open: true,
                      title: `${entry.action} · ${entry.entity_id}`,
                      type: 'row',
                      rowMode: 'audit',
                      auditActor: entry.actor_name,
                      auditDetail: entry,
                      kv: [
                        { label: 'Timestamp', value: entry.timestamp },
                        { label: 'Actor', value: entry.actor_name },
                        { label: 'IP Address', value: entry.ip_address },
                        { label: 'Module', value: entry.module },
                        { label: 'Entity', value: `${entry.entity_type} · ${entry.entity_id}` },
                      ],
                    })
                  }
                  onGenerateQrPdf={() => {
                    if (apiConnected && workspace.firstCert) {
                      apiMutations
                        .issueCertificate(workspace.firstCert.id)
                        .then((r) => {
                          syncFromApi().catch(() => {});
                          showToast(`Issued ${r.certificate.cert_verification_code} · QR generated`);
                        })
                        .catch((err) => showToast(err instanceof Error ? err.message : 'Issue failed'));
                    } else {
                      showToast('PDF queued · Celery worker');
                    }
                  }}
                  onUpdateOkrKR={(okrId, keyResults) => {
                    if (!apiConnected) return;
                    apiMutations
                      .updateOkrProgress(okrId, { key_results: keyResults })
                      .then(() => {
                        syncFromApi().catch(() => {});
                        showToast('OKR Key Results updated');
                      })
                      .catch((err) => showToast(err instanceof Error ? err.message : 'OKR update failed'));
                  }}
                  onOpenPolicyModal={() => setPolicyModalOpen(true)}
                  onImportCrmCsv={() =>
                    setDrawer({
                      open: true,
                      title: 'Bulk CSV Lead Import (LinkedIn / Apollo / Crunchbase)',
                      type: 'detail',
                      crmKind: 'csvImport',
                      kv: [{ label: 'Supported Formats', value: 'LinkedIn Sales Nav, Apollo.io, Crunchbase CSV' }],
                    })
                  }
                  onCreateInteractionFollowup={(interactionId) => {
                    if (!apiConnected) return;
                    apiMutations
                      .createInteractionFollowup(interactionId)
                      .then((res) => {
                        syncFromApi().catch(() => {});
                        showToast(
                          res.already_exists
                            ? `Follow-up already linked: ${res.task_code}`
                            : `Created sprint follow-up task ${res.task_code}`,
                        );
                      })
                      .catch((err) => showToast(err instanceof Error ? err.message : 'Follow-up creation failed'));
                  }}
                  onOpenNewGrant={() =>
                    setDrawer({
                      open: true,
                      title: 'Register Government Grant Scheme',
                      type: 'detail',
                      compKind: 'newGrant',
                      kv: [{ label: 'Module', value: 'Grants & Compliance (M7)' }],
                    })
                  }
                  onOpenNewPartner={() =>
                    setDrawer({
                      open: true,
                      title: 'Add Knowledge Partner & Bank KYC',
                      type: 'detail',
                      compKind: 'newPartner',
                      kv: [{ label: 'KYC Gate', value: 'Cancelled cheque leaf + Indian IFSC required' }],
                    })
                  }
                  onSyncCloudCosts={() => {
                    if (!apiConnected) return;
                    apiMutations
                      .syncCloudCosts()
                      .then((r) => {
                        syncFromApi().catch(() => {});
                        showToast(`Cloud ₹${r.total_cloud_inr} + SaaS ₹${r.total_saas_inr} synced to Project P&L`);
                      })
                      .catch((err) => showToast(err instanceof Error ? err.message : 'Cloud sync failed'));
                  }}
                  onOpenNewIncident={() =>
                    setDrawer({
                      open: true,
                      title: 'Log Production Incident Post-Mortem',
                      type: 'detail',
                      infraKind: 'newIncident',
                      kv: [{ label: 'Module', value: 'IT & DevOps Uptime (M8)' }],
                    })
                  }
                  onSearchWiki={async (q) => {
                    if (!apiConnected) return;
                    const rows = await apiMutations.searchWiki(q);
                    return rows.map((w) => ({
                      id: w.slug,
                      db_id: w.id,
                      version_num: w.version_num,
                      section: w.section,
                      title: w.title,
                      meta: w.meta_label,
                      body: w.body,
                      code: w.code_snippet,
                    }));
                  }}
                  onCreateWiki={async (payload) => {
                    if (!apiConnected) return;
                    await apiMutations.createWikiPage(payload);
                    await syncFromApi();
                    showToast(`Created Wiki page "${payload.title}"`);
                  }}
                  onUpdateWiki={async (slug, payload) => {
                    if (!apiConnected) return;
                    await apiMutations.updateWikiPage(slug, payload);
                    await syncFromApi();
                    showToast(`Saved new revision on ${slug}`);
                  }}
                  onFetchWikiRevisions={(slug) => apiMutations.fetchWikiRevisions(slug)}
                  onFetchWikiDiff={(slug, v1, v2) => apiMutations.fetchWikiDiff(slug, v1, v2)}
                  onConfirmSop={async (sopId) => {
                    if (!apiConnected) return;
                    await apiMutations.confirmSopRead(sopId);
                    await syncFromApi();
                    showToast('SOP read confirmation recorded');
                  }}
                  onCreateSop={async (payload) => {
                    if (!apiConnected) return;
                    await apiMutations.createSop(payload);
                    await syncFromApi();
                    showToast(`Created SOP "${payload.title}"`);
                  }}
                  onCreateMom={async (payload) => {
                    if (!apiConnected) return;
                    await apiMutations.createMom(payload);
                    await syncFromApi();
                    showToast(`Saved MoM "${payload.meeting_title}"`);
                  }}
                  onToggleMom={async (actionId, done) => {
                    if (!apiConnected) return;
                    await apiMutations.updateMom(actionId, { done });
                    await syncFromApi();
                  }}
                  onConvertMomTask={async (actionId) => {
                    if (!apiConnected) return;
                    const res = await apiMutations.convertMomToTask(actionId);
                    await syncFromApi();
                    showToast(`Converted MoM item → Sprint Task ${res.task_code}`);
                  }}
                  onDownloadBrandAsset={async (asset) => {
                    if (!apiConnected) return;
                    const blob = await apiMutations.downloadBrandAsset(asset.id);
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = `${asset.asset_name.toLowerCase().replace(/\s+/g, '-')}.${asset.format_label.toLowerCase()}`;
                    a.click();
                    URL.revokeObjectURL(url);
                    showToast(`Downloaded ${asset.asset_name}`);
                  }}
                  onOpenNewAdr={() =>
                    setDrawer({
                      open: true,
                      title: 'Create Architecture Decision Record (ADR)',
                      type: 'detail',
                      kbKind: 'newAdr',
                      kv: [{ label: 'Module', value: 'Knowledge Base (M9)' }],
                    })
                  }
                  onSaveCalculator={handleSaveCalculator}
                  onToast={showToast}
                />
              ))}
            </div>
          </main>
        </div>
      </div>

      <MobileBottomNav
        role={role}
        activeModuleId={currentModule.id}
        rbacMatrix={rbacMatrix}
        onNavigate={(id) => navigate(id, 0)}
        onToggleBurger={toggleBurger}
      />

      {showOverlay && (
        <div
          className="ov"
          onClick={() => {
            setPaletteOpen(false);
            setPolicyModalOpen(false);
            setPolicyDismissed(true);
            setDrawer((prev) => (prev ? { ...prev, open: false } : null));
          }}
        />
      )}

      <SlideOverDrawer
        drawer={drawer}
        onClose={() => setDrawer((prev) => (prev ? { ...prev, open: false } : null))}
        onToast={showToast}
        onApproveAction={handleApproveAction}
        onCreateSubmit={handleCreateSubmit}
        onAddComment={async (itemId, comment) => {
          if (!apiConnected) return;
          try {
            await apiMutations.addApprovalComment(itemId, comment);
            await syncFromApi();
            showToast('Comment saved to audit trail');
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Comment failed');
          }
        }}
        onEscalate={async (payload) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.createEscalation(payload);
            await syncFromApi();
            showToast(`Escalated (${res.task_code}) · Tech Lead notified`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Escalation failed');
          }
        }}
        onRecordPayment={async (invoiceId, payload) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.recordInvoicePayment(invoiceId, payload);
            await syncFromApi();
            showToast(`${res.invoice_number} → ${res.invoice_status} (Bal ₹${res.remaining_balance})`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Payment failed');
          }
        }}
        onCreditNote={async (invoiceId, payload) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.issueCreditNote(invoiceId, payload);
            await syncFromApi();
            showToast(`Credit note issued on ${res.invoice_number}`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Credit note failed');
          }
        }}
        onDownloadDocument={async (kind, id) => {
          if (!apiConnected) return;
          try {
            let content = '';
            let filename = 'document.txt';
            let mime = 'text/plain';
            if (kind === 'invoice' && id) {
              content = await apiMutations.fetchInvoiceDocument(id);
              filename = `peoplesync-invoice-${id.slice(0, 8)}.html`;
              mime = 'text/html';
            } else if (kind === 'payslip' && id) {
              content = await apiMutations.fetchPayslipDocument(id);
              filename = `peoplesync-payslip-${id.slice(0, 8)}.html`;
              mime = 'text/html';
            } else if (kind === 'grant-csv') {
              content = await apiMutations.exportGrantUcCsv();
              filename = 'grant-soe-uc-pack.csv';
              mime = 'text/csv';
            } else if (kind === 'gst-pack') {
              const pack = await apiMutations.exportGstPack();
              content = JSON.stringify(pack, null, 2);
              filename = 'ca-gst-tally-pack.json';
              mime = 'application/json';
            }
            const blob = new Blob([content], { type: mime });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = filename;
            a.click();
            URL.revokeObjectURL(url);
            showToast(`Downloaded ${filename}`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Download failed');
          }
        }}
        onRunPayroll={async (periodLabel) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.runMonthlyPayroll(periodLabel);
            await syncFromApi();
            showToast(`Payroll batch generated (${res.period_label} · ₹${res.total_payout})`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Payroll run failed');
          }
        }}
        onSignoffMilestone={async (milestoneId) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.signoffMilestone(milestoneId);
            await syncFromApi();
            showToast(
              res.triggered_invoice
                ? `Milestone signed off → Draft Invoice ${res.triggered_invoice} created!`
                : 'Milestone signed off',
            );
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Sign-off failed');
          }
        }}
        onDecideCr={async (crId, decision) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.decideChangeRequest(crId, decision);
            await syncFromApi();
            showToast(`${res.code} → ${res.status}`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'CR decision failed');
          }
        }}
        onUpdateBugStatus={async (bugId, status) => {
          if (!apiConnected) return;
          try {
            await apiMutations.updateBugStatus(bugId, status);
            await syncFromApi();
            showToast(`Bug updated → ${status}`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Bug update failed');
          }
        }}
        onSignoffRelease={async (releaseId, notes) => {
          if (!apiConnected) return;
          try {
            await apiMutations.signoffRelease(releaseId, notes);
            await syncFromApi();
            showToast('Release signed off → KB Changelog & Client Portal updated');
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Release sign-off failed');
          }
        }}
        onSaveTaskPr={async (taskCode, prUrl) => {
          if (!apiConnected) return;
          try {
            await apiMutations.updateTask(taskCode, { pr_url: prUrl });
            await syncFromApi();
            showToast(`PR URL linked to ${taskCode}`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Failed to save PR link');
          }
        }}
        onAddTaskComment={async (taskCode, bodyText) => {
          if (!apiConnected) return;
          try {
            await apiMutations.addTaskComment(taskCode, bodyText);
            await syncFromApi();
            showToast(`Comment added to ${taskCode}`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Task comment failed');
          }
        }}
        onSubmitScorecard={async (applicantId, payload) => {
          if (!apiConnected) return;
          try {
            await apiMutations.submitScorecard(applicantId, payload);
            await syncFromApi();
            showToast(`Scorecard saved (${payload.recommendation})`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Scorecard failed');
          }
        }}
        onConvertApplicant={async (applicantId) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.convertApplicant(applicantId, {});
            await syncFromApi();
            showToast(`Converted (${res.user_email} · ${res.intern.status})`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Conversion failed');
          }
        }}
        onSaveInternDocs={async (internId, payload) => {
          if (!apiConnected) return;
          try {
            await apiMutations.updateInternOnboarding(internId, payload);
            await syncFromApi();
            showToast('Onboarding GitHub & NOC saved');
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Save failed');
          }
        }}
        onEsignIntern={async (internId) => {
          if (!apiConnected) return;
          try {
            await apiMutations.esignInternDocs(internId);
            await syncFromApi();
            showToast('Offer Letter & NDA e-signed');
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'E-sign failed');
          }
        }}
        onActivateIntern={async (internId) => {
          if (!apiConnected) return;
          try {
            await apiMutations.activateIntern(internId);
            await syncFromApi();
            showToast('Intern activated · IT repo ticket created');
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Activation blocked');
          }
        }}
        onSubmitReview={async (payload) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.submitMentorReview(payload);
            await syncFromApi();
            showToast(`Review saved · PPO ${res.ppo_score_pct}% (${res.eligibility})`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Review failed');
          }
        }}
        onDownloadInternPdf={async (internId, kind) => {
          if (!apiConnected) return;
          try {
            const blob = await apiMutations.downloadInternPdf(internId, kind);
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `${kind}-${internId.slice(0, 8)}.pdf`;
            a.click();
            URL.revokeObjectURL(url);
            showToast(`Downloaded ${kind}.pdf`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'PDF download failed');
          }
        }}
        onOpenVerifyCert={(code) => {
          setDrawer((prev) => (prev ? { ...prev, open: false } : null));
          window.history.pushState({}, '', `/verify/${encodeURIComponent(code)}`);
          setVerifyCode(code);
        }}
        onUpdateEmployeeKyc={async (empId, payload) => {
          if (!apiConnected) return;
          try {
            await apiMutations.updateEmployeeKyc(empId, payload);
            await syncFromApi();
            showToast('Employee KYC & bank details encrypted and saved');
            setDrawer((prev) => (prev ? { ...prev, open: false } : null));
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'KYC update failed');
          }
        }}
        onDownloadRelievingPdf={async (personName) => {
          if (!apiConnected) return;
          try {
            const blob = await apiMutations.downloadRelievingLetterPdf(personName);
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `relieving-${personName.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.pdf`;
            a.click();
            URL.revokeObjectURL(url);
            showToast(`Downloaded Relieving Letter for ${personName}`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Relieving letter blocked until assets are returned');
          }
        }}
        onSubmitAppraisal={async (payload) => {
          if (!apiConnected) return;
          try {
            await apiMutations.submitAppraisal(payload);
            await syncFromApi();
            showToast(`Appraisal review saved for ${payload.employee_name}`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Appraisal save failed');
          }
        }}
        onAddAccountContact={async (accountId, payload) => {
          if (!apiConnected) return;
          try {
            await apiMutations.addAccountContact(accountId, payload);
            await syncFromApi();
            showToast(`Added contact ${payload.full_name}`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Add contact failed');
          }
        }}
        onGeneratePortalLink={async (accountName) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.generatePortalMagicLink(accountName);
            const fullUrl = `${window.location.origin}${res.portal_path}`;
            await navigator.clipboard?.writeText(fullUrl).catch(() => {});
            showToast(`Copied signed 14d magic link: ${res.portal_path}`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Magic link generation failed');
          }
        }}
        onOpenPortalToken={(portalPath) => {
          const tok = portalPath.replace(/^\/portal\//, '');
          setDrawer((prev) => (prev ? { ...prev, open: false } : null));
          window.history.pushState({}, '', `/portal/${encodeURIComponent(tok)}`);
          setPortalToken(tok);
        }}
        onUpdateDealProb={async (dealId, prob) => {
          if (!apiConnected) return;
          try {
            await apiMutations.updateDeal(dealId, { probability_pct: prob });
            await syncFromApi();
            showToast(`Deal probability updated to ${prob}%`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Update failed');
          }
        }}
        onMarkDealWon={async (dealId) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.moveDealStage(dealId, 'Won');
            await syncFromApi();
            const inv = res?.provisioned?.invoice_number;
            showToast(inv ? `Deal Won · Provisioned Project & Draft ${inv}` : 'Deal moved to Won');
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Stage update failed');
          }
        }}
        onDownloadQuotationPdf={async (quoteId) => {
          if (!apiConnected) return;
          try {
            const blob = await apiMutations.downloadQuotationPdf(quoteId);
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `quotation-${quoteId.slice(0, 8)}.pdf`;
            a.click();
            URL.revokeObjectURL(url);
            showToast('Downloaded Commercial Quotation PDF');
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Quotation PDF failed');
          }
        }}
        onImportLeadsCsv={async (payload) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.importLeadsCsv(payload);
            await syncFromApi();
            showToast(`Imported ${res.deals_imported} deals & ${res.contacts_imported} contacts (${res.source})`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'CSV import failed');
          }
        }}
        onUpdateObligation={async (obligationId, payload) => {
          if (!apiConnected) return;
          try {
            await apiMutations.updateObligation(obligationId, payload);
            await syncFromApi();
            showToast(`Statutory filing updated (${payload.status})`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Update failed');
          }
        }}
        onSaveTrancheArtifacts={async (trancheId, payload) => {
          if (!apiConnected) return;
          try {
            await apiMutations.updateTrancheArtifacts(trancheId, payload);
            await syncFromApi();
            showToast('Tranche UC / SoE / Audit Report artifacts saved');
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Artifact update failed');
          }
        }}
        onDispatchTranche={async (trancheId, payload) => {
          if (!apiConnected) return;
          try {
            await apiMutations.dispatchTranche(trancheId, payload);
            await syncFromApi();
            showToast(`Tranche dispatched (${payload.tracking_id})`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Dispatch blocked: missing artifacts');
          }
        }}
        onUploadVaultFile={async (docId, payload) => {
          if (!apiConnected) return;
          try {
            await apiMutations.uploadVaultFile(docId, payload);
            await syncFromApi();
            showToast(`Encrypted & uploaded ${payload.filename} to Legal Vault`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Vault upload failed');
          }
        }}
        onGenerateVaultShare={async (docId, fileId, recipient) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.generateVaultShareLink(docId, fileId, recipient);
            const url = `${window.location.origin}${res.watermarked_download_path}`;
            await navigator.clipboard?.writeText(url).catch(() => {});
            window.open(res.watermarked_download_path, '_blank', 'noopener,noreferrer');
            showToast(`Watermarked 15m share link copied (${res.folder})`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Share link failed');
          }
        }}
        onCreateGrant={async (payload) => {
          if (!apiConnected) return;
          try {
            await apiMutations.createGrant(payload);
            await syncFromApi();
            showToast(`Registered grant ${payload.name}`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Grant creation failed');
          }
        }}
        onCreatePartner={async (payload) => {
          if (!apiConnected) return;
          try {
            await apiMutations.createKnowledgePartner(payload);
            await syncFromApi();
            showToast(`Added Knowledge Partner ${payload.partner_name} (KYC Verified)`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Partner creation failed');
          }
        }}
        onAssignAsset={async (assetId, payload) => {
          if (!apiConnected) return;
          try {
            await apiMutations.assignHardwareAsset(assetId, payload);
            await syncFromApi();
            showToast(`Assigned custody to ${payload.holder_name}`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Asset assignment failed');
          }
        }}
        onReturnAsset={async (assetId) => {
          if (!apiConnected) return;
          try {
            await apiMutations.returnHardwareAsset(assetId);
            await syncFromApi();
            showToast('Asset returned to IT Custody');
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Return failed');
          }
        }}
        onDownloadAssetHandoverPdf={async (assetId) => {
          if (!apiConnected) return;
          try {
            const blob = await apiMutations.downloadAssetHandoverPdf(assetId);
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `asset-handover-${assetId.slice(0, 8)}.pdf`;
            a.click();
            URL.revokeObjectURL(url);
            await syncFromApi();
            showToast('Downloaded Asset Handover PDF');
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Handover PDF failed');
          }
        }}
        onCreateIncident={async (payload) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.createIncident(payload);
            await syncFromApi();
            showToast(`Logged incident ${res.code}`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Create incident failed');
          }
        }}
        onUpdateIncident={async (incidentId, payload) => {
          if (!apiConnected) return;
          try {
            await apiMutations.updateIncident(incidentId, payload);
            await syncFromApi();
            showToast('Incident post-mortem updated');
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Update incident failed');
          }
        }}
        onRotateSecret={async (secretId) => {
          if (!apiConnected) return;
          try {
            await apiMutations.rotateSecret(secretId);
            await syncFromApi();
            showToast('Secret rotation timestamp recorded (0 days)');
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Secret rotation failed');
          }
        }}
        onCreateAdr={async (payload) => {
          if (!apiConnected) return;
          try {
            await apiMutations.createAdr(payload);
            await syncFromApi();
            showToast(`Created ${payload.code}`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Create ADR failed');
          }
        }}
        onUpdateAdr={async (adrId, payload) => {
          if (!apiConnected) return;
          try {
            await apiMutations.updateAdr(adrId, payload);
            await syncFromApi();
            showToast('Updated ADR record');
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Update ADR failed');
          }
        }}
        onInviteUser={async (payload) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.inviteUser(payload);
            await syncFromApi();
            showToast(`Invited ${res.email} (${res.role_name})`);
            return res;
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Invite failed');
          }
        }}
        onForceResetPassword={async (userId) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.forceResetPassword(userId);
            await syncFromApi();
            showToast(`Reset password & revoked ${res.sessions_revoked} session(s)`);
            return res;
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Password reset failed');
          }
        }}
        onUpdateUserStatus={async (userId, st) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.updateUserStatus(userId, st);
            await syncFromApi();
            showToast(`User status → ${res.status}`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Status update failed');
          }
        }}
        onRevokeSession={async (sessionId) => {
          if (!apiConnected) return;
          try {
            await apiMutations.revokeSession(sessionId);
            const updated = await apiMutations.listSessions();
            setDrawer((prev) => (prev ? { ...prev, adminSessions: updated } : null));
            await syncFromApi();
            showToast('Session revoked immediately');
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Revoke failed');
          }
        }}
        onKillUserSessions={async (userId) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.killUserSessions(userId);
            await syncFromApi();
            showToast(`Kill-switch revoked ${res.revoked_count} active session(s)`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Kill-switch failed');
          }
        }}
        onCreateCustomRole={async (payload) => {
          if (!apiConnected) return;
          try {
            const res = await apiMutations.createCustomRole(payload);
            setRbacMatrix((prev) => ({ ...prev, ...res.rbac_matrix }));
            await syncFromApi();
            showToast(`Created custom role "${res.name}"`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Role creation failed');
          }
        }}
        onSetup2fa={async () => {
          if (!apiConnected) return;
          try {
            return await apiMutations.setup2fa();
          } catch (err) {
            showToast(err instanceof Error ? err.message : '2FA setup failed');
          }
        }}
        onEnable2fa={async (code) => {
          if (!apiConnected) return;
          try {
            await apiMutations.enable2fa(code);
            const me = await fetchMeApi();
            setCurrentUser(me.user);
            await syncFromApi();
            showToast('TOTP 2FA enabled on your account');
          } catch (err) {
            showToast(err instanceof Error ? err.message : '2FA verification failed');
          }
        }}
        onDisable2fa={async (password, code) => {
          if (!apiConnected) return;
          try {
            await apiMutations.disable2fa({ password, code });
            const me = await fetchMeApi();
            setCurrentUser(me.user);
            await syncFromApi();
            showToast('TOTP 2FA disabled');
          } catch (err) {
            showToast(err instanceof Error ? err.message : '2FA disable failed');
          }
        }}
      />

      <CommandPalette
        open={paletteOpen}
        commands={commands}
        onClose={() => setPaletteOpen(false)}
      />

      <PolicySignatureModal
        open={policyModalOpen}
        policyName={workspace.policiesPending?.[0] ?? 'NDA & IP Assignment'}
        userName={currentUser?.full_name ?? ''}
        onClose={() => {
          setPolicyModalOpen(false);
          setPolicyDismissed(true);
        }}
        onAcknowledge={async (payload) => {
          if (!apiConnected) return;
          try {
            await apiMutations.acknowledgePolicy(payload);
            setPolicyModalOpen(false);
            setPolicyDismissed(false);
            await syncFromApi();
            showToast(`${payload.policy_name} e-signed · Full access unlocked`);
          } catch (err) {
            showToast(err instanceof Error ? err.message : 'Signature failed');
          }
        }}
      />

      {toastMsg && <div className="ts">{toastMsg}</div>}
    </>
  );
}
