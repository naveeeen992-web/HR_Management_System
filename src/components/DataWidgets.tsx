import { useState } from 'react';
import type {
  AlertBlock,
  CalendarBlock,
  CardGridBlock,
  ChecklistBlock,
  FeedBlock,
  KanbanBlock,
  KanbanCard,
  KanbanColumn,
  TableBlock,
} from '../types/nuvamos';
import { Badge } from './Badge';

export function DataTable({
  block,
  rowsOverride,
  onRowClick,
}: {
  block: TableBlock;
  rowsOverride?: string[][];
  onRowClick: (block: TableBlock, row: string[], rowIndex: number) => void;
}) {
  const filters = block.filter ? ['All', ...block.filter.split(',')] : [];
  const [activeFilter, setActiveFilter] = useState('All');
  const rows = rowsOverride ?? block.rows;
  const visibleRows = rows
    .map((row, originalIndex) => ({ row, originalIndex }))
    .filter(({ row }) => activeFilter === 'All' || row.join(' ').includes(activeFilter));

  return (
    <section className="c full">
      <div className="th">
        <h3>{block.title}</h3>
        {filters.length > 0 && (
          <div className="ch">
            {filters.map((f) => (
              <button
                key={f}
                type="button"
                className={`chip${activeFilter === f ? ' on' : ''}`}
                onClick={() => setActiveFilter(f)}
              >
                {f}
              </button>
            ))}
          </div>
        )}
      </div>
      <div className="tw">
        <table>
          <thead>
            <tr>
              {block.columns.map((col) => (
                <th key={col}>{col}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {visibleRows.map(({ row, originalIndex }) => (
              <tr key={originalIndex} onClick={() => onRowClick(block, row, originalIndex)}>
                {row.map((cellVal, cIdx) => (
                  <td key={cIdx}>
                    <Badge value={cellVal} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function KanbanBoard({
  block,
  columnsOverride,
  onMoveCard,
  onCardClick,
}: {
  block: KanbanBlock;
  columnsOverride?: KanbanColumn[];
  onMoveCard: (boardId: string, cardId: string, fromCol: string, toCol: string) => void;
  onCardClick: (card: KanbanCard, columnName: string) => void;
}) {
  const columns = columnsOverride ?? block.columns;
  const [dragInfo, setDragInfo] = useState<{ cardId: string; fromCol: string } | null>(null);
  const [hoverCol, setHoverCol] = useState<string | null>(null);

  return (
    <section className="c full">
      <h3>{block.title}</h3>
      <div className="kb">
        {columns.map((col) => (
          <div
            key={col.name}
            className={`kc${hoverCol === col.name ? ' over' : ''}`}
            onDragOver={(e) => {
              e.preventDefault();
              setHoverCol(col.name);
            }}
            onDragLeave={() => setHoverCol(null)}
            onDrop={(e) => {
              e.preventDefault();
              setHoverCol(null);
              if (dragInfo && dragInfo.fromCol !== col.name) {
                onMoveCard(block.id, dragInfo.cardId, dragInfo.fromCol, col.name);
              }
              setDragInfo(null);
            }}
          >
            <div className="kh">
              {col.name}
              <span>{col.cards.length}</span>
            </div>
            {col.cards.map((card) => (
              <div
                key={card.id}
                className="kd"
                draggable
                onDragStart={() => setDragInfo({ cardId: card.id, fromCol: col.name })}
                onDragEnd={() => {
                  setDragInfo(null);
                  setHoverCol(null);
                }}
                onClick={() => onCardClick(card, col.name)}
              >
                <b>{card.title}</b>
                {card.meta && <small>{card.meta}</small>}
                {card.badge && <Badge value={card.badge} />}
              </div>
            ))}
          </div>
        ))}
      </div>
    </section>
  );
}

export function Checklist({
  block,
  checkedState,
  onToggle,
}: {
  block: ChecklistBlock;
  checkedState?: boolean[];
  onToggle: (id: string, index: number, total: number, initialDone: number) => void;
}) {
  const items = block.items;
  const states =
    checkedState ?? items.map((_, i) => i < block.initialDone);

  return (
    <section className="c">
      <h3>{block.title}</h3>
      <ul className="cl">
        {items.map((label, i) => (
          <li
            key={label}
            className={states[i] ? 'dn2' : ''}
            onClick={() => onToggle(block.id, i, items.length, block.initialDone)}
          >
            <i />
            {label}
          </li>
        ))}
      </ul>
    </section>
  );
}

export function CalendarView({ block }: { block: CalendarBlock }) {
  const daysOfWeek = ['S', 'M', 'T', 'W', 'T', 'F', 'S'];
  const byDay = new Map<number, typeof block.events>();
  for (const ev of block.events) {
    const arr = byDay.get(ev.day) ?? [];
    arr.push(ev);
    byDay.set(ev.day, arr);
  }

  return (
    <section className="c full">
      <h3>{block.title} · Dec 2026</h3>
      <div className="cal">
        {daysOfWeek.map((d, i) => (
          <b key={i}>{d}</b>
        ))}
        <u />
        <u />
        {Array.from({ length: 31 }, (_, i) => {
          const day = i + 1;
          const evs = byDay.get(day) ?? [];
          return (
            <div key={day} className={day === 6 ? 'td' : ''}>
              <span>{day}</span>
              {evs.map((e, idx) => (
                <em key={idx} className={e.tone}>
                  {e.label}
                </em>
              ))}
            </div>
          );
        })}
      </div>
    </section>
  );
}

export function CardGrid({
  block,
  onCardClick,
}: {
  block: CardGridBlock;
  onCardClick: (title: string, subtitle?: string, detail?: string) => void;
}) {
  return (
    <section className="c full">
      {block.title && <h3>{block.title}</h3>}
      <div className="cds">
        {block.cards.map((card) => {
          const initials = card.title
            .split(' ')
            .map((w) => w[0])
            .join('')
            .slice(0, 2);
          return (
            <div
              key={card.title}
              className="cdi"
              onClick={() => onCardClick(card.title, card.subtitle, card.detail)}
            >
              <i className="av">{initials}</i>
              <b>{card.title}</b>
              {card.subtitle && <small>{card.subtitle}</small>}
              {card.detail && <small>{card.detail}</small>}
              {card.badge && <Badge value={card.badge} />}
            </div>
          );
        })}
      </div>
    </section>
  );
}

export function ActivityFeed({ block }: { block: FeedBlock }) {
  return (
    <section className="c">
      <h3>{block.title}</h3>
      <ul className="fd">
        {block.items.map((item, idx) => (
          <li key={idx}>
            <i className="av">{item.actor[0]}</i>
            <div>
              <b>{item.actor}</b> {item.message}
              <small>{item.time}</small>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function AlertBanner({ block }: { block: AlertBlock }) {
  if (!block.text) return null;
  return <div className="al full">⚠ {block.text}</div>;
}

