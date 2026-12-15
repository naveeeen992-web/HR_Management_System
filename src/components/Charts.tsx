import { useState } from 'react';
import type {
  AreaBlock,
  BarBlock,
  DonutBlock,
  GaugeBlock,
  HeatmapBlock,
  KpiBlock,
  OkrDetailItem,
  ProgressBlock,
  RadarBlock,
} from '../types/nuvamos';
import { sparklinePoints } from '../utils/format';
import { Badge } from './Badge';

const CHART_COLORS = ['var(--ac)', '#4fb6a3', '#e2a43b', '#c76bb0'];

export function KpiGrid({ block }: { block: KpiBlock }) {
  return (
    <div className="kp full">
      {block.items.map((item) => {
        const isNeg = item.delta.startsWith('-');
        return (
          <div className="c" key={item.label}>
            <div className="lb">{item.label}</div>
            <div className="vl">{item.value}</div>
            <div className={`dl ${isNeg ? 'neg' : 'pos'}`}>
              <span>{item.delta}</span>
              <svg className="sp" viewBox="0 0 90 32" aria-hidden="true">
                <polyline
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.6"
                  points={sparklinePoints(item.label)}
                />
              </svg>
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function AreaChart({ block }: { block: AreaBlock }) {
  if (block.labels.length === 0 || block.series.length === 0) {
    return (
      <section className="c">
        <h3>{block.title}</h3>
        <div style={{ color: 'var(--mu)', fontSize: 12.5 }}>No series data loaded from DB.</div>
      </section>
    );
  }
  const flat = block.series.flat();
  const maxVal = Math.max(...flat, 1) * 1.1;
  const stepX = block.labels.length > 1 ? 400 / (block.labels.length - 1) : 400;

  return (
    <section className="c">
      <h3>{block.title}</h3>
      <svg viewBox="0 0 400 168" className="ch2" role="img" aria-label={block.title}>
        {block.series.map((serie, sIdx) => {
          const pts = serie
            .map((v, i) => `${i * stepX},${150 - (v / maxVal) * 130}`)
            .join(' ');
          const color = CHART_COLORS[sIdx % CHART_COLORS.length];
          return (
            <g key={sIdx}>
              <polygon points={`0,150 ${pts} 400,150`} fill={color} fillOpacity="0.12" />
              <polyline points={pts} fill="none" stroke={color} strokeWidth="2.2" />
            </g>
          );
        })}
        {block.labels.map((lbl, i) => (
          <text
            key={lbl}
            x={Math.min(385, Math.max(12, i * stepX))}
            y="164"
            textAnchor="middle"
          >
            {lbl}
          </text>
        ))}
      </svg>
      {block.names.length > 0 && (
        <div className="lgd">
          {block.names.map((name, k) => (
            <span key={name}>
              <i style={{ background: CHART_COLORS[k % CHART_COLORS.length] }} />
              {name}
            </span>
          ))}
        </div>
      )}
    </section>
  );
}

export function BarChart({ block }: { block: BarBlock }) {
  if (block.labels.length === 0 || block.series.length === 0) {
    return (
      <section className="c">
        <h3>{block.title}</h3>
        <div style={{ color: 'var(--mu)', fontSize: 12.5 }}>No chart data loaded from DB.</div>
      </section>
    );
  }
  const colW = 400 / block.labels.length;
  const stackedTotals = block.labels.map((_, i) =>
    block.series.reduce((sum, s) => sum + Math.max(0, s[i] ?? 0), 0),
  );
  const absValues = block.series.flat().map((v) => Math.abs(v));
  const maxVal = Math.max(...(block.stacked ? stackedTotals : absValues), 1) * 1.1;

  return (
    <section className="c">
      <h3>{block.title}</h3>
      <svg viewBox="0 0 400 168" className="ch2" role="img" aria-label={block.title}>
        {block.labels.map((lbl, i) => {
          let yAccum = 0;
          return (
            <g key={lbl}>
              {block.series.map((serie, k) => {
                const raw = serie[i] ?? 0;
                const h = (Math.abs(raw) / maxVal) * 130;
                const bw = block.stacked ? colW * 0.55 : (colW * 0.7) / block.series.length;
                const bx = block.stacked
                  ? i * colW + colW * 0.225
                  : i * colW + colW * 0.15 + k * bw;
                const by = block.stacked ? 150 - yAccum - h : 150 - h;
                yAccum += h;
                const fill = raw < 0 ? 'var(--bd)' : CHART_COLORS[k % CHART_COLORS.length];
                return (
                  <rect key={k} x={bx} y={by} width={bw} height={h} rx="2" fill={fill}>
                    <title>{`${lbl}${block.names[k] ? ` · ${block.names[k]}` : ''}: ${raw}`}</title>
                  </rect>
                );
              })}
              <text x={i * colW + colW / 2} y="164" textAnchor="middle">
                {lbl}
              </text>
            </g>
          );
        })}
      </svg>
      {block.names.length > 0 && (
        <div className="lgd">
          {block.names.map((name, k) => (
            <span key={name}>
              <i style={{ background: CHART_COLORS[k % CHART_COLORS.length] }} />
              {name}
            </span>
          ))}
        </div>
      )}
    </section>
  );
}

export function DonutChart({ block }: { block: DonutBlock }) {
  const total = block.items.reduce((sum, x) => sum + x.value, 0) || 1;
  const radius = 40;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;

  return (
    <section className="c">
      <h3>{block.title}</h3>
      <div className="dn">
        <svg viewBox="0 0 100 100" role="img" aria-label={block.title}>
          <g transform="rotate(-90 50 50)" fill="none" strokeWidth="14">
            {block.items.map((item, k) => {
              const dash = (item.value / total) * circumference;
              const currentOffset = offset;
              offset += dash;
              return (
                <circle
                  key={item.label}
                  cx="50"
                  cy="50"
                  r={radius}
                  stroke={CHART_COLORS[k % CHART_COLORS.length]}
                  strokeDasharray={`${dash} ${circumference - dash}`}
                  strokeDashoffset={-currentOffset}
                />
              );
            })}
          </g>
        </svg>
        <ul>
          {block.items.map((item, k) => (
            <li key={item.label}>
              <i style={{ background: CHART_COLORS[k % CHART_COLORS.length] }} />
              {item.label}
              <b>{item.value}%</b>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

export function GaugeChart({ block }: { block: GaugeBlock }) {
  const pct = Math.min(100, Math.max(0, (block.value / block.max) * 100));
  return (
    <section className="c">
      <h3>{block.title}</h3>
      <svg viewBox="0 0 200 112" className="gg" role="img" aria-label={block.title}>
        <path
          d="M20 100A80 80 0 0 1 180 100"
          fill="none"
          stroke="var(--ln)"
          strokeWidth="14"
          strokeLinecap="round"
        />
        <path
          d="M20 100A80 80 0 0 1 180 100"
          fill="none"
          stroke="var(--ok)"
          strokeWidth="14"
          strokeLinecap="round"
          pathLength={100}
          strokeDasharray={`${pct} 100`}
        />
        <text x="100" y="86" textAnchor="middle" className="gv">
          {block.value}
        </text>
        <text x="100" y="106" textAnchor="middle">
          {block.unit}
        </text>
      </svg>
    </section>
  );
}

export function ProgressList({
  block,
  okrDetails,
  onUpdateOkrKR,
  policiesPendingCount,
  onOpenPolicyModal,
}: {
  block: ProgressBlock;
  okrDetails?: OkrDetailItem[];
  onUpdateOkrKR?: (okrId: string, keyResults: { title: string; progress_pct: number }[]) => void;
  policiesPendingCount?: number;
  onOpenPolicyModal?: () => void;
}) {
  const [expandedOkrId, setExpandedOkrId] = useState<string | null>(null);
  const [draftKrs, setDraftKrs] = useState<Record<string, { title: string; progress_pct: number }[]>>({});

  return (
    <section className="c">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
        <h3 style={{ margin: 0 }}>{block.title}</h3>
        {onOpenPolicyModal && (
          <button
            type="button"
            className={policiesPendingCount ? 'pb' : 'sec'}
            style={{ fontSize: 12, padding: '4px 10px' }}
            onClick={onOpenPolicyModal}
          >
            {policiesPendingCount ? `✍ Sign Policy (${policiesPendingCount})` : '✍ View / Sign Policy'}
          </button>
        )}
      </div>
      {okrDetails && okrDetails.length > 0
        ? okrDetails.map((okr) => {
            const krs = draftKrs[okr.id] ?? okr.key_results ?? [];
            const isOpen = expandedOkrId === okr.id || okrDetails.length <= 2;
            return (
              <div className="pr" key={okr.id} style={{ paddingBottom: 6 }}>
                <div
                  style={{ cursor: 'pointer' }}
                  onClick={() => setExpandedOkrId((prev) => (prev === okr.id ? null : okr.id))}
                >
                  <span>
                    {okr.objective} <small style={{ color: 'var(--mu)' }}>({okr.owner_name})</small>
                  </span>
                  <em>
                    <Badge value={okr.status} /> {okr.progress_pct}%
                  </em>
                </div>
                <div className="tr">
                  <i style={{ width: `${okr.progress_pct}%` }} />
                </div>
                {isOpen && krs.length > 0 && (
                  <div style={{ marginTop: 8, paddingLeft: 10, borderLeft: '2px solid var(--ln)' }}>
                    {krs.map((kr, idx) => (
                      <div key={kr.title} style={{ marginTop: 6 }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12 }}>
                          <span>{kr.title}</span>
                          <b>{kr.progress_pct}%</b>
                        </div>
                        <input
                          type="range"
                          min={0}
                          max={100}
                          value={kr.progress_pct}
                          style={{ width: '100%', accentColor: 'var(--ac)' }}
                          onChange={(e) => {
                            const val = Number(e.target.value);
                            const next = krs.map((item, k) => (k === idx ? { ...item, progress_pct: val } : item));
                            setDraftKrs((prev) => ({ ...prev, [okr.id]: next }));
                          }}
                          onMouseUp={() => onUpdateOkrKR?.(okr.id, draftKrs[okr.id] ?? krs)}
                          onTouchEnd={() => onUpdateOkrKR?.(okr.id, draftKrs[okr.id] ?? krs)}
                        />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })
        : block.items.map((item) => (
            <div className="pr" key={item.label}>
              <div>
                <span>{item.label}</span>
                <em>{item.badge ? <Badge value={item.badge} /> : `${item.percent}%`}</em>
              </div>
              <div className="tr">
                <i style={{ width: `${item.percent}%` }} />
              </div>
            </div>
          ))}
    </section>
  );
}

export function Heatmap({ block }: { block: HeatmapBlock }) {
  const daysCount = block.days?.length || 14;
  return (
    <section className="c">
      <h3>{block.title}</h3>
      <div className="hm">
        {block.rows.map((row, rIdx) => (
          <div key={row}>
            <span>{row}</span>
            {Array.from({ length: daysCount }, (_, i) => {
              const v = block.values?.[rIdx]?.[i] ?? 0;
              const dayLbl = block.days?.[i] ?? `Day ${i + 1}`;
              return (
                <i
                  key={i}
                  style={{ '--v': Math.max(0.06, v / 100) } as React.CSSProperties}
                  title={`${row} · ${dayLbl}: ${v}%`}
                />
              );
            })}
          </div>
        ))}
      </div>
    </section>
  );
}

export function RadarChart({ block }: { block: RadarBlock }) {
  const axes = block.axes.length ? block.axes : ['Code quality', 'Punctuality', 'Problem solving', 'Ownership'];
  const maxVal = block.max || 5;
  const cx = 130;
  const cy = 115;
  const radius = 78;
  const count = axes.length;

  const pt = (idx: number, ratio: number) => {
    const angle = -Math.PI / 2 + (idx * 2 * Math.PI) / count;
    return [cx + Math.cos(angle) * radius * ratio, cy + Math.sin(angle) * radius * ratio];
  };

  return (
    <section className="c">
      <h3>{block.title}</h3>
      {block.series.length === 0 ? (
        <div style={{ color: 'var(--mu)', fontSize: 12.5 }}>No rubric evaluations recorded yet.</div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <svg viewBox="0 0 260 230" className="ch2" role="img" aria-label={block.title}>
            {[0.2, 0.4, 0.6, 0.8, 1].map((lvl) => (
              <polygon
                key={lvl}
                points={axes.map((_, i) => pt(i, lvl).join(',')).join(' ')}
                fill="none"
                stroke="var(--ln)"
                strokeWidth="1"
              />
            ))}
            {axes.map((ax, i) => {
              const [x2, y2] = pt(i, 1);
              const [lx, ly] = pt(i, 1.18);
              return (
                <g key={ax}>
                  <line x1={cx} y1={cy} x2={x2} y2={y2} stroke="var(--ln)" strokeWidth="1" />
                  <text
                    x={lx}
                    y={ly}
                    textAnchor="middle"
                    dominantBaseline="middle"
                    style={{ fontSize: 9.5, fill: 'var(--mu)' }}
                  >
                    {ax}
                  </text>
                </g>
              );
            })}
            {block.series.map((s, sIdx) => {
              const polyPts = axes
                .map((_, i) => pt(i, Math.min(1, Math.max(0.05, (s.values[i] ?? 0) / maxVal))).join(','))
                .join(' ');
              const col = CHART_COLORS[sIdx % CHART_COLORS.length];
              return (
                <polygon
                  key={s.name}
                  points={polyPts}
                  fill={col}
                  fillOpacity={sIdx === 0 ? 0.24 : 0.1}
                  stroke={col}
                  strokeWidth="2"
                />
              );
            })}
          </svg>
          <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', fontSize: 11.5 }}>
            {block.series.map((s, idx) => (
              <span key={s.name} style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                <i
                  style={{
                    width: 9,
                    height: 9,
                    borderRadius: 99,
                    background: CHART_COLORS[idx % CHART_COLORS.length],
                    display: 'inline-block',
                  }}
                />
                {s.name}
              </span>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}

