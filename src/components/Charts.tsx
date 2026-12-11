import type {
  AreaBlock,
  BarBlock,
  DonutBlock,
  GaugeBlock,
  HeatmapBlock,
  KpiBlock,
  ProgressBlock,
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

export function ProgressList({ block }: { block: ProgressBlock }) {
  return (
    <section className="c">
      <h3>{block.title}</h3>
      {block.items.map((item) => (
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

