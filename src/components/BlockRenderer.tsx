import type { WorkspaceData } from '../api/hydrate';
import type {
  AccessLevel,
  Block,
  KanbanCard,
  KanbanColumn,
  RoleName,
  TableBlock,
} from '../types/nuvamos';
import {
  AreaChart,
  BarChart,
  DonutChart,
  GaugeChart,
  Heatmap,
  KpiGrid,
  ProgressList,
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
  BrandKit,
  GstCalculator,
  QrVerifier,
  RbacMatrix,
  RuleBuilder,
  TaskTimer,
  WikiView,
} from './SpecializedWidgets';

interface BlockRendererProps {
  block: Block;
  workspace: WorkspaceData;
  kanbanOverrides: Record<string, KanbanColumn[]>;
  tableOverrides: Record<string, string[][]>;
  checklistState: Record<string, boolean[]>;
  rbacMatrix: Record<RoleName, AccessLevel[]>;
  timerSeconds: number;
  timerRunning: boolean;
  onRowClick: (block: TableBlock, row: string[], rowIndex: number) => void;
  onMoveCard: (boardId: string, cardId: string, fromCol: string, toCol: string) => void;
  onCardClick: (card: KanbanCard, columnName: string) => void;
  onGridCardClick: (title: string, subtitle?: string, detail?: string) => void;
  onToggleChecklist: (id: string, index: number, total: number, initialDone: number) => void;
  onCycleRbac: (role: RoleName, moduleIdx: number, next: AccessLevel) => void;
  onToggleTimer: (meta?: { taskCode: string; projectId?: string; billable: boolean }) => void;
  onToast: (msg: string) => void;
  onTestRule?: () => void;
  onGenerateQrPdf?: () => void;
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
    case 'pg':
      return <ProgressList block={{ ...block, items: workspace.progress[block.id] ?? block.items }} />;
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
      return (
        <DataTable
          block={block}
          rowsOverride={props.tableOverrides[block.id] ?? workspace.tables[block.id]}
          onRowClick={props.onRowClick}
        />
      );
    case 'kb':
      return (
        <KanbanBoard
          block={block}
          columnsOverride={props.kanbanOverrides[block.id] ?? workspace.kanbans[block.id]}
          onMoveCard={props.onMoveCard}
          onCardClick={props.onCardClick}
        />
      );
    case 'cl': {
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
      return <CalendarView block={{ ...block, events: (block.id && workspace.calendars[block.id]) || block.events }} />;
    case 'cd':
      return (
        <CardGrid
          block={{ ...block, cards: workspace.cards[block.id] ?? block.cards }}
          onCardClick={props.onGridCardClick}
        />
      );
    case 'fd':
      return <ActivityFeed block={{ ...block, items: workspace.feeds[block.id] ?? block.items }} />;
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
          onToast={props.onToast}
        />
      );
    case 'rule':
      return <RuleBuilder onToast={props.onToast} onTestRule={props.onTestRule} />;
    case 'qr':
      return <QrVerifier cert={workspace.firstCert} onToast={props.onToast} onGeneratePdf={props.onGenerateQrPdf} />;
    case 'wk':
      return <WikiView pages={workspace.wikiPages} />;
    case 'br':
      return <BrandKit onToast={props.onToast} />;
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
