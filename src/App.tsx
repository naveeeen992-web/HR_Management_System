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
import { CommandPalette, SlideOverDrawer, type CommandItem } from './components/Overlays';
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
  const [rbacMatrix, setRbacMatrix] = useState<Record<RoleName, AccessLevel[]>>(INITIAL_ACCESS);
  const [kanbanOverrides, setKanbanOverrides] = useState<Record<string, KanbanColumn[]>>({});
  const [tableOverrides, setTableOverrides] = useState<Record<string, string[][]>>({});
  const [checklistState, setChecklistState] = useState<Record<string, boolean[]>>({});
  const [timerSeconds, setTimerSeconds] = useState(0);
  const [timerRunning, setTimerRunning] = useState(false);
  const [apiConnected, setApiConnected] = useState(false);
  const [dateRange, setDateRange] = useState<DateRangeFilter>('MTD');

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
    },
    [dateRange],
  );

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
    }
    const detail = isApproval && itemId ? workspace.approvalDetails?.[itemId] : undefined;
    const isDelivery = block.id === 'delivery-rag' || block.id === 'milestone-risk';
    const projectKind = isMilestone ? 'milestone' : isCr ? 'cr' : isBug ? 'bug' : isRelease ? 'release' : undefined;
    setDrawer({
      open: true,
      title: row[0],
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
    });
  };

  const handleKanbanCardClick = (card: KanbanCard, colName: string) => {
    setActivePopover(null);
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
    handleCardDetail(card.title, card.meta, colName);
  };

  const handleCardDetail = (title: string, subtitle?: string, detail?: string) => {
    setActivePopover(null);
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

  const handleCycleRbac = async (targetRole: RoleName, moduleIdx: number, next: AccessLevel) => {
    setRbacMatrix((prev) => {
      const updated = [...prev[targetRole]];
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

  const showOverlay = Boolean(drawer?.open || paletteOpen);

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
                  onTestRule={() => {
                    if (apiConnected && workspace.firstRuleId) {
                      apiMutations
                        .testAutomationRule(workspace.firstRuleId)
                        .then((r) =>
                          showToast(
                            `Dry run "${r.rule}": ${r.match_count} matched (${r.matched_entities.join(', ')})`,
                          ),
                        )
                        .catch((err) => showToast(err instanceof Error ? err.message : 'Rule test failed'));
                    } else {
                      showToast('Dry run executed');
                    }
                  }}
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
      />

      <CommandPalette
        open={paletteOpen}
        commands={commands}
        onClose={() => setPaletteOpen(false)}
      />

      {toastMsg && <div className="ts">{toastMsg}</div>}
    </>
  );
}
