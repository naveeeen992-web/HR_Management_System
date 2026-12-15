import type { WorkspaceData } from '../api/hydrate';
import type {
  AccessLevel,
  AuditLogDetailItem,
  Block,
  BrandAssetItem,
  KanbanCard,
  KanbanColumn,
  TableBlock,
  WikiDiffResult,
  WikiPageItem,
  WikiRevisionItem,
} from '../types/nuvamos';
import {
  AreaChart,
  BarChart,
  DonutChart,
  GaugeChart,
  Heatmap,
  KpiGrid,
  ProgressList,
  RadarChart,
} from './Charts';
import {
  ActivityFeed,
  AlertBanner,
  CalendarView,
  CardGrid,
  Checklist,
  DataTable,
  KanbanBoard,
} from './DataWidgets';
import {
  AuditStreamPanel,
  BackupHealthConsole,
  BrandKit,
  GstCalculator,
  MomWorkspace,
  QrVerifier,
  RbacMatrix,
  RuleBuilder,
  SopDirectory,
  TaskTimer,
  WebhookTestConsole,
  WikiView,
} from './SpecializedWidgets';

interface BlockRendererProps {
  block: Block;
  workspace: WorkspaceData;
  kanbanOverrides: Record<string, KanbanColumn[]>;
  tableOverrides: Record<string, string[][]>;
  checklistState: Record<string, boolean[]>;
  rbacMatrix: Record<string, AccessLevel[]>;
  timerSeconds: number;
  timerRunning: boolean;
  onRowClick: (block: TableBlock, row: string[], rowIndex: number) => void;
  onMoveCard: (boardId: string, cardId: string, fromCol: string, toCol: string) => void;
  onCardClick: (card: KanbanCard, columnName: string) => void;
  onGridCardClick: (title: string, subtitle?: string, detail?: string) => void;
  onToggleChecklist: (id: string, index: number, total: number, initialDone: number) => void;
  onCycleRbac: (role: string, moduleIdx: number, next: AccessLevel) => void;
  onToggleTimer: (meta?: { taskCode: string; projectId?: string; billable: boolean }) => void;
  onToast: (msg: string) => void;
  onTestRule?: (ruleId?: string) => void;
  onCreateRule?: (payload: { name: string; trigger_event: string; condition_expr: string; action_expr: string }) => Promise<void> | void;
  onUpdateRule?: (ruleId: string, payload: { name?: string; trigger_event?: string; condition_expr?: string; action_expr?: string; is_active?: boolean }) => Promise<void> | void;
  onDeleteRule?: (ruleId: string) => Promise<void> | void;
  onOpenCustomRoleModal?: () => void;
  onOpenInviteUser?: () => void;
  onOpenActiveSessions?: () => void;
  onTestWebhook?: (payload: { provider: string; event_name: string; target_url?: string; payload?: Record<string, unknown> }) => Promise<{ status: string; signature: string; latency_ms: number; mode: string } | void>;
  onTriggerBackup?: () => Promise<void> | void;
  onFilterAuditLogs?: (params: { module?: string; q?: string }) => Promise<AuditLogDetailItem[] | void>;
  onSelectAuditEntry?: (entry: AuditLogDetailItem) => void;
  onGenerateQrPdf?: () => void;
  onUpdateOkrKR?: (okrId: string, keyResults: { title: string; progress_pct: number }[]) => void;
  onOpenPolicyModal?: () => void;
  onImportCrmCsv?: () => void;
  onCreateInteractionFollowup?: (interactionId: string) => void;
  onOpenNewGrant?: () => void;
  onOpenNewPartner?: () => void;
  onSyncCloudCosts?: () => void;
  onOpenNewIncident?: () => void;
  onSearchWiki?: (q: string) => Promise<WikiPageItem[] | void> | void;
  onCreateWiki?: (payload: {
    slug: string;
    section: string;
    title: string;
    body: string;
    code_snippet: string;
  }) => Promise<void> | void;
  onUpdateWiki?: (
    slug: string,
    payload: { section?: string; title?: string; body?: string; code_snippet?: string; change_summary?: string },
  ) => Promise<void> | void;
  onFetchWikiRevisions?: (slug: string) => Promise<WikiRevisionItem[]>;
  onFetchWikiDiff?: (slug: string, fromVer?: number, toVer?: number) => Promise<WikiDiffResult>;
  onConfirmSop?: (sopId: string) => Promise<void> | void;
  onCreateSop?: (payload: { title: string; department: string; department_steps: string; content_markdown: string }) => Promise<void> | void;
  onCreateMom?: (payload: {
    meeting_title: string;
    attendees: string;
    agenda_notes: string;
    actions: { action_text: string; owner_name: string; done: boolean }[];
  }) => Promise<void> | void;
  onToggleMom?: (actionId: string, done: boolean) => Promise<void> | void;
  onConvertMomTask?: (actionId: string) => Promise<void> | void;
  onDownloadBrandAsset?: (asset: BrandAssetItem) => void;
  onOpenNewAdr?: () => void;
  onSaveCalculator?: (payload: {
    mode: 'q' | 'i';
    interState: boolean;
    subtotal: number;
    total: number;
    clientName?: string;
    clientGstin?: string;
    dueDate?: string;
    lines: { description: string; sac_code?: string; qty: number; rate: number }[];
  }) => void;
}

export function BlockRenderer(props: BlockRendererProps) {
  const { block, workspace } = props;

  switch (block.kind) {
    case 'k':
      return <KpiGrid block={{ ...block, items: workspace.kpis[block.id] ?? block.items }} />;
    case 'area': {
      const c = block.id ? (workspace.charts[block.id] as { labels?: string[]; series?: number[][] } | undefined) : undefined;
      return (
        <AreaChart
          block={{
            ...block,
            labels: c?.labels ?? block.labels,
            series: c?.series ?? block.series,
          }}
        />
      );
    }
    case 'bar': {
      const c = block.id ? (workspace.charts[block.id] as { labels?: string[]; series?: number[][] } | undefined) : undefined;
      return (
        <BarChart
          block={{
            ...block,
            labels: c?.labels ?? block.labels,
            series: c?.series ?? block.series,
          }}
        />
      );
    }
    case 'don': {
      const items = block.id ? (workspace.charts[block.id] as { label: string; value: number }[] | undefined) : undefined;
      return <DonutChart block={{ ...block, items: items ?? block.items }} />;
    }
    case 'g': {
      const g = block.id ? (workspace.charts[block.id] as { value: number; max: number; unit: string } | undefined) : undefined;
      return (
        <GaugeChart
          block={{
            ...block,
            value: g?.value ?? block.value,
            max: g?.max ?? block.max,
            unit: g?.unit ?? block.unit,
          }}
        />
      );
    }
    case 'rad': {
      const r = block.id
        ? (workspace.charts[block.id] as { axes?: string[]; max?: number; series?: { name: string; values: number[] }[] } | undefined)
        : undefined;
      return (
        <RadarChart
          block={{
            ...block,
            axes: r?.axes ?? block.axes,
            max: r?.max ?? block.max,
            series: r?.series ?? block.series,
          }}
        />
      );
    }
    case 'pg':
      if (block.id === 'backup-storage') {
        return (
          <>
            <ProgressList block={{ ...block, items: workspace.progress[block.id] ?? block.items }} />
            <BackupHealthConsole
              snapshots={workspace.backupSnapshots ?? []}
              onTriggerBackup={props.onTriggerBackup}
            />
          </>
        );
      }
      return (
        <ProgressList
          block={{ ...block, items: workspace.progress[block.id] ?? block.items }}
          okrDetails={block.id === 'q4-okrs' ? workspace.okrDetails : undefined}
          onUpdateOkrKR={block.id === 'q4-okrs' ? props.onUpdateOkrKR : undefined}
          policiesPendingCount={block.id === 'policy-acks' ? workspace.policiesPending.length : undefined}
          onOpenPolicyModal={block.id === 'policy-acks' ? props.onOpenPolicyModal : undefined}
        />
      );
    case 'hm': {
      const hm = block.id ? workspace.charts[block.id] : undefined;
      if (Array.isArray(hm)) {
        return <Heatmap block={{ ...block, rows: hm as string[] }} />;
      }
      const structured = hm as { rows?: string[]; days?: string[]; values?: number[][] } | undefined;
      return (
        <Heatmap
          block={{
            ...block,
            rows: structured?.rows ?? block.rows,
            days: structured?.days,
            values: structured?.values,
          }}
        />
      );
    }
    case 't':
      if (block.id === 'audit-stream' && props.onSelectAuditEntry) {
        return (
          <AuditStreamPanel
            auditDetails={workspace.auditDetails ?? {}}
            auditIds={workspace.auditIds ?? []}
            onFilterAuditLogs={props.onFilterAuditLogs}
            onSelectAuditEntry={props.onSelectAuditEntry}
          />
        );
      }
      return (
        <DataTable
          block={block}
          rowsOverride={props.tableOverrides[block.id] ?? workspace.tables[block.id]}
          onRowClick={props.onRowClick}
          secondaryActionLabel={block.id === 'user-directory' ? 'Active Sessions' : undefined}
          onSecondaryAction={block.id === 'user-directory' ? props.onOpenActiveSessions : undefined}
          actionLabel={
            block.id === 'mou-partners'
              ? '+ Add Partner + Bank KYC'
              : block.id === 'cloud-resources'
                ? '⟳ Sync Cloud Spend → P&L'
                : block.id === 'post-mortems'
                  ? '+ Log Incident Post-Mortem'
                  : block.id === 'adr-log'
                    ? '+ New ADR'
                    : block.id === 'user-directory'
                      ? '+ Invite User'
                      : undefined
          }
          onAction={
            block.id === 'mou-partners'
              ? props.onOpenNewPartner
              : block.id === 'cloud-resources'
                ? props.onSyncCloudCosts
                : block.id === 'post-mortems'
                  ? props.onOpenNewIncident
                  : block.id === 'adr-log'
                    ? props.onOpenNewAdr
                    : block.id === 'user-directory'
                      ? props.onOpenInviteUser
                      : undefined
          }
        />
      );
    case 'kb':
      return (
        <KanbanBoard
          block={block}
          columnsOverride={props.kanbanOverrides[block.id] ?? workspace.kanbans[block.id]}
          onMoveCard={props.onMoveCard}
          onCardClick={props.onCardClick}
          onImportCsv={block.id === 'crm-pipeline' ? props.onImportCrmCsv : undefined}
        />
      );
    case 'cl': {
      if (block.id === 'mom-sprint-review' && (workspace.momItems?.length ?? 0) > 0) {
        return (
          <MomWorkspace
            moms={workspace.momItems}
            onCreateMom={props.onCreateMom}
            onToggleMom={props.onToggleMom}
            onConvertTask={props.onConvertMomTask}
          />
        );
      }
      const cl = workspace.checklists[block.id];
      return (
        <Checklist
          block={{
            ...block,
            items: cl?.items ?? block.items,
            initialDone: cl?.done ?? block.initialDone,
          }}
          checkedState={props.checklistState[block.id]}
          onToggle={props.onToggleChecklist}
        />
      );
    }
    case 'cal':
      return (
        <CalendarView
          block={{ ...block, events: (block.id && workspace.calendars[block.id]) || block.events }}
          annualEvents={block.id === 'statutory-cal' ? workspace.annualStatutoryEvents : undefined}
        />
      );
    case 'cd':
      if (block.id === 'sops-cards' && (workspace.sopDetails?.length ?? 0) > 0) {
        return (
          <SopDirectory
            sops={workspace.sopDetails}
            onConfirmRead={props.onConfirmSop}
            onCreateSop={props.onCreateSop}
          />
        );
      }
      if (block.id === 'webhooks-cards') {
        return (
          <>
            <WebhookTestConsole onTestWebhook={props.onTestWebhook} />
            <CardGrid
              block={{ ...block, cards: workspace.cards[block.id] ?? block.cards }}
              onCardClick={props.onGridCardClick}
            />
          </>
        );
      }
      return (
        <CardGrid
          block={{ ...block, cards: workspace.cards[block.id] ?? block.cards }}
          onCardClick={props.onGridCardClick}
          actionLabel={block.id === 'active-grants' ? '+ New Grant Scheme' : undefined}
          onAction={block.id === 'active-grants' ? props.onOpenNewGrant : undefined}
        />
      );
    case 'fd':
      return (
        <ActivityFeed
          block={block}
          itemsOverride={workspace.feeds[block.id] ?? block.items}
          onCreateFollowup={block.id === 'crm-interactions' ? props.onCreateInteractionFollowup : undefined}
        />
      );
    case 'al':
      return <AlertBanner block={{ ...block, text: workspace.alerts[block.id] ?? block.text }} />;
    case 'calc':
      return (
        <GstCalculator
          mode={block.mode}
          clients={workspace.clients}
          onToast={props.onToast}
          onSaveDocument={props.onSaveCalculator}
        />
      );
    case 'rbac':
      return (
        <RbacMatrix
          matrix={props.rbacMatrix}
          onCycleCell={props.onCycleRbac}
          onOpenCustomRoleModal={props.onOpenCustomRoleModal}
          onToast={props.onToast}
        />
      );
    case 'rule':
      return (
        <RuleBuilder
          rules={workspace.automationRules ?? []}
          onToast={props.onToast}
          onCreateRule={props.onCreateRule}
          onUpdateRule={props.onUpdateRule}
          onDeleteRule={props.onDeleteRule}
          onTestRule={props.onTestRule}
        />
      );
    case 'qr':
      return <QrVerifier cert={workspace.firstCert} onToast={props.onToast} onGeneratePdf={props.onGenerateQrPdf} />;
    case 'wk':
      return (
        <WikiView
          pages={workspace.wikiPages}
          onSearchWiki={props.onSearchWiki}
          onCreateWiki={props.onCreateWiki}
          onUpdateWiki={props.onUpdateWiki}
          onFetchRevisions={props.onFetchWikiRevisions}
          onFetchDiff={props.onFetchWikiDiff}
        />
      );
    case 'br':
      return (
        <BrandKit
          brandAssets={workspace.brandAssets}
          onDownloadAsset={props.onDownloadBrandAsset}
          onToast={props.onToast}
        />
      );
    case 'tm':
      return (
        <TaskTimer
          seconds={props.timerSeconds}
          running={props.timerRunning}
          taskOptions={Object.keys(workspace.taskDetails ?? {})}
          projectOptions={workspace.projectOptions ?? []}
          onToggle={props.onToggleTimer}
        />
      );
  }
}
