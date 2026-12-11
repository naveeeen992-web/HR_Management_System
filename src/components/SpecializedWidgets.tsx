import { useMemo, useState } from 'react';
import { ACCESS_META, RBAC_MODULES, ROLES } from '../data/rbac';
import type { AccessLevel, RoleName, WikiPageItem } from '../types/nuvamos';
import { formatInr, hashString } from '../utils/format';

interface CalcLine {
  label: string;
  qty: number;
  rate: number;
}

export function GstCalculator({
  mode,
  clients = [],
  onToast,
  onSaveDocument,
}: {
  mode: 'q' | 'i';
  clients?: { name: string; gstin: string }[];
  onToast: (msg: string) => void;
  onSaveDocument?: (payload: {
    mode: 'q' | 'i';
    interState: boolean;
    subtotal: number;
    total: number;
    clientName?: string;
    clientGstin?: string;
    dueDate?: string;
    lines: { description: string; sac_code?: string; qty: number; rate: number }[];
  }) => void;
}) {
  const isQuote = mode === 'q';
  const [interState, setInterState] = useState(false);
  const [clientName, setClientName] = useState(clients[0]?.name ?? 'COXBIT Technologies');
  const [clientGstin, setClientGstin] = useState(clients[0]?.gstin ?? '33AAFCC1234K1Z2');
  const [dueDate, setDueDate] = useState('Jan 15');
  const [sacCode, setSacCode] = useState('998314');
  const [lines, setLines] = useState<CalcLine[]>(() => [
    { label: isQuote ? 'Engineering sprint module' : 'Milestone delivery (SAC 998314)', qty: 1, rate: 0 },
  ]);

  const subtotal = lines.reduce((sum, l) => sum + (Number(l.qty) || 0) * (Number(l.rate) || 0), 0);
  const gst = subtotal * 0.18;
  const total = subtotal + gst;
  const tds = subtotal * 0.1;

  const updateLine = (index: number, patch: Partial<CalcLine>) => {
    setLines((prev) => prev.map((item, i) => (i === index ? { ...item, ...patch } : item)));
  };

  return (
    <section className="c full">
      <div className="th">
        <h3>{isQuote ? 'Quotation calculator' : 'Invoice builder'}</h3>
        <div className="ch">
          <button
            type="button"
            className={`chip${!interState ? ' on' : ''}`}
            onClick={() => setInterState(false)}
          >
            Intra-state · CGST+SGST
          </button>
          <button
            type="button"
            className={`chip${interState ? ' on' : ''}`}
            onClick={() => setInterState(true)}
          >
            Inter-state · IGST
          </button>
        </div>
      </div>

      <div className="split">
        <div>
          {!isQuote && (
            <div className="cr" style={{ gridTemplateColumns: '1.3fr 1fr .7fr .6fr', marginBottom: 10 }}>
              <input
                list="fin-clients-list"
                value={clientName}
                placeholder="Client name"
                aria-label="Client name"
                onChange={(e) => {
                  const val = e.target.value;
                  setClientName(val);
                  const found = clients.find((c) => c.name === val);
                  if (found) setClientGstin(found.gstin);
                }}
              />
              <datalist id="fin-clients-list">
                {clients.map((c) => (
                  <option key={c.name} value={c.name} />
                ))}
              </datalist>
              <input
                value={clientGstin}
                placeholder="GSTIN (15 chars)"
                aria-label="Client GSTIN"
                onChange={(e) => setClientGstin(e.target.value.toUpperCase())}
              />
              <input
                value={sacCode}
                placeholder="SAC"
                aria-label="SAC/HSN Code"
                onChange={(e) => setSacCode(e.target.value)}
              />
              <input
                value={dueDate}
                placeholder="Due date"
                aria-label="Due date"
                onChange={(e) => setDueDate(e.target.value)}
              />
            </div>
          )}
          {lines.map((line, idx) => (
            <div className="cr" key={idx}>
              <input
                value={line.label}
                aria-label="Line item description"
                onChange={(e) => updateLine(idx, { label: e.target.value })}
              />
              <input
                type="number"
                value={line.qty}
                aria-label={isQuote ? 'Hours' : 'Quantity'}
                onChange={(e) => updateLine(idx, { qty: Number(e.target.value) })}
              />
              <input
                type="number"
                value={line.rate}
                aria-label="Rate in INR"
                onChange={(e) => updateLine(idx, { rate: Number(e.target.value) })}
              />
              <button
                type="button"
                className="ib"
                style={{ width: 32, height: 32 }}
                title="Remove row"
                onClick={() => setLines((prev) => prev.filter((_, i) => i !== idx))}
              >
                ✕
              </button>
            </div>
          ))}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 8 }}>
            <small style={{ color: 'var(--mu)' }}>
              {isQuote ? 'Module · Hours · Rate card ₹/hr' : 'Description · Qty · Rate ₹'}
            </small>
            <button
              type="button"
              className="sec"
              onClick={() => setLines((prev) => [...prev, { label: 'New line item', qty: 1, rate: 10000 }])}
            >
              ＋ Add line
            </button>
          </div>
        </div>

        <div className="pv">
          <h5>PeopleSync · {isQuote ? 'Commercial Quotation' : 'Tax Invoice'}</h5>
          <div>
            <span>Subtotal</span>
            <span>{formatInr(subtotal)}</span>
          </div>
          {interState ? (
            <div>
              <span>IGST 18%</span>
              <span>{formatInr(gst)}</span>
            </div>
          ) : (
            <>
              <div>
                <span>CGST 9%</span>
                <span>{formatInr(gst / 2)}</span>
              </div>
              <div>
                <span>SGST 9%</span>
                <span>{formatInr(gst / 2)}</span>
              </div>
            </>
          )}
          <div className="tt">
            <span>Total</span>
            <span>{formatInr(total)}</span>
          </div>
          {isQuote ? (
            <div>
              <span>Validity</span>
              <span>30 days</span>
            </div>
          ) : (
            <>
              <div>
                <span>Less TDS 10%</span>
                <span>{formatInr(tds)}</span>
              </div>
              <div>
                <span>Net receivable</span>
                <span>{formatInr(total - tds)}</span>
              </div>
            </>
          )}
          <div className="row" style={{ marginTop: 12 }}>
            <button
              type="button"
              className="pb"
              onClick={() => {
                if (onSaveDocument) {
                  onSaveDocument({
                    mode,
                    interState,
                    subtotal,
                    total,
                    clientName,
                    clientGstin,
                    dueDate,
                    lines: lines.map((l) => ({
                      description: l.label,
                      sac_code: sacCode || '998314',
                      qty: Number(l.qty) || 1,
                      rate: Number(l.rate) || 0,
                    })),
                  });
                } else {
                  onToast(
                    isQuote
                      ? `Quotation saved (${formatInr(total)} incl. GST)`
                      : `Invoice queued (${formatInr(total)} incl. GST)`,
                  );
                }
              }}
            >
              {isQuote ? 'Save quotation' : 'Issue GST invoice'}
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}

const CYCLE_ORDER: AccessLevel[] = ['F', 'W', 'R', 'S', 'N'];

export function RbacMatrix({
  matrix,
  onCycleCell,
  onToast,
}: {
  matrix: Record<RoleName, AccessLevel[]>;
  onCycleCell: (role: RoleName, moduleIdx: number, next: AccessLevel) => void;
  onToast: (msg: string) => void;
}) {
  const displayRoles = ROLES.filter((r) => r !== 'Admin');

  const exportJson = () => {
    const json = JSON.stringify(matrix, null, 2);
    if (navigator.clipboard) {
      navigator.clipboard.writeText(json).catch(() => {});
    }
    onToast('Policy JSON copied to clipboard');
  };

  return (
    <section className="c full">
      <h3>Permission matrix · module × role (click a cell to change)</h3>
      <div className="tw">
        <table className="rb">
          <thead>
            <tr>
              <th>Module</th>
              {displayRoles.map((role) => (
                <th key={role}>{role}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {RBAC_MODULES.map((modName, modIdx) => (
              <tr key={modName}>
                <td>
                  {modIdx + 1}. {modName}
                </td>
                {displayRoles.map((role) => {
                  const val = matrix[role][modIdx];
                  const meta = ACCESS_META[val];
                  return (
                    <td
                      key={role}
                      title="Click to cycle permission"
                      onClick={() => {
                        const next = CYCLE_ORDER[(CYCLE_ORDER.indexOf(val) + 1) % CYCLE_ORDER.length];
                        onCycleCell(role, modIdx, next);
                      }}
                    >
                      <span className={`bg ${meta.tone}`}>{meta.label}</span>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="row">
        <button
          type="button"
          className="sec"
          onClick={() => onToast('Custom role builder · available in Admin Pro')}
        >
          ＋ Custom role builder
        </button>
        <button type="button" className="sec" onClick={exportJson}>
          Export policy JSON
        </button>
      </div>
    </section>
  );
}

export function RuleBuilder({
  onToast,
  onTestRule,
}: {
  onToast: (msg: string) => void;
  onTestRule?: () => void;
}) {
  return (
    <section className="c full">
      <h3>Rule builder · Trigger → Condition → Action</h3>
      <div className="rl">
        <div>
          <small>WHEN</small>Invoice becomes overdue
        </div>
        <i>→</i>
        <div>
          <small>IF</small>Overdue &gt; 7 days
        </div>
        <i>→</i>
        <div>
          <small>THEN</small>Email client + notify Founder
        </div>
      </div>
      <div className="row">
        <button type="button" className="pb" onClick={() => onToast('Rule saved · v1 active')}>
          Save rule
        </button>
        <button
          type="button"
          className="sec"
          onClick={() => {
            if (onTestRule) onTestRule();
            else onToast('Dry run executed');
          }}
        >
          Test run
        </button>
      </div>
    </section>
  );
}

export function QrVerifier({
  cert,
  onToast,
  onGeneratePdf,
}: {
  cert: { id: string; code: string; intern_name: string; track: string } | null;
  onToast: (msg: string) => void;
  onGeneratePdf?: () => void;
}) {
  const code = cert?.code ?? 'NONE';
  const rects = useMemo(() => {
    let h = hashString(code);
    const out: { x: number; y: number }[] = [];
    for (let y = 0; y < 21; y++) {
      for (let x = 0; x < 21; x++) {
        h = (h * 1103515245 + 12345) >>> 0;
        const finder = (x < 7 && y < 7) || (x > 13 && y < 7) || (x < 7 && y > 13);
        const on = finder
          ? x % 6 === 0 ||
            y % 6 === 0 ||
            x === 14 ||
            x === 20 ||
            y === 14 ||
            y === 20 ||
            (x % 6 > 1 && x % 6 < 5 && y % 6 > 1 && y % 6 < 5)
          : ((h >> 16) & 1) === 1;
        if (on) out.push({ x, y });
      }
    }
    return out;
  }, [code]);

  if (!cert) {
    return (
      <section className="c">
        <h3>Certificate · QR verification</h3>
        <div style={{ color: 'var(--mu)', fontSize: 12.5 }}>No certificates queued in database.</div>
      </section>
    );
  }

  return (
    <section className="c">
      <h3>Certificate · QR verification</h3>
      <svg viewBox="-1 -1 23 23" width="150" fill="var(--ink)" aria-label="Certificate QR">
        {rects.map((r, idx) => (
          <rect key={idx} x={r.x} y={r.y} width="1" height="1" />
        ))}
      </svg>
      <p>
        <b>
          {cert.intern_name} · {cert.track}
        </b>
        <br />
        <small style={{ color: 'var(--mu)' }}>
          peoplesync.in/verify/{cert.code} · tamper-evident ID
        </small>
      </p>
      <button
        type="button"
        className="pb"
        onClick={() => {
          if (onGeneratePdf) onGeneratePdf();
          else onToast('PDF queued · Celery worker');
        }}
      >
        Generate PDF
      </button>
    </section>
  );
}

export function WikiView({ pages }: { pages: WikiPageItem[] }) {
  const [activeId, setActiveId] = useState<string>('');
  if (pages.length === 0) {
    return (
      <section className="c full">
        <h3>Company Wiki</h3>
        <div style={{ color: 'var(--mu)', fontSize: 12.5 }}>No wiki pages found in database.</div>
      </section>
    );
  }
  const page = pages.find((p) => p.id === activeId) ?? pages[0];

  return (
    <section className="c full">
      <h3>
        Company Wiki · {page.section} / {page.title}
      </h3>
      <div className="wk">
        <ul>
          <li>▾ Documentation</li>
          {pages.map((p) => (
            <li
              key={p.id}
              className={p.id === page.id ? 'on' : ''}
              onClick={() => setActiveId(p.id)}
            >
              &nbsp;&nbsp;{p.title}
            </li>
          ))}
        </ul>
        <div>
          <h2 style={{ margin: '0 0 6px' }}>{page.title}</h2>
          <small style={{ color: 'var(--mu)' }}>{page.meta}</small>
          <p>{page.body}</p>
          <pre>{page.code}</pre>
        </div>
      </div>
    </section>
  );
}

const BRAND_SWATCHES = [
  { name: 'PeopleSync Indigo', hex: '#3F3BD6' },
  { name: 'Teal Signal', hex: '#17B6A0' },
  { name: 'Ink', hex: '#17181C' },
  { name: 'Paper', hex: '#F6F5F1' },
  { name: 'Amber', hex: '#E2A43B' },
];

export function BrandKit({ onToast }: { onToast: (msg: string) => void }) {
  return (
    <section className="c full">
      <h3>Brand kit · click a swatch to copy hex</h3>
      <div className="sw">
        {BRAND_SWATCHES.map((swatch) => (
          <div
            key={swatch.hex}
            onClick={() => {
              if (navigator.clipboard) {
                navigator.clipboard.writeText(swatch.hex).catch(() => {});
              }
              onToast(`Copied ${swatch.hex}`);
            }}
          >
            <i style={{ background: swatch.hex }} />
            <span>
              {swatch.name}
              <br />
              {swatch.hex}
            </span>
          </div>
        ))}
      </div>
    </section>
  );
}

export function TaskTimer({
  seconds,
  running,
  taskOptions = ['NOS-142'],
  projectOptions = [],
  onToggle,
}: {
  seconds: number;
  running: boolean;
  taskOptions?: string[];
  projectOptions?: { id: string; name: string }[];
  onToggle: (meta?: { taskCode: string; projectId?: string; billable: boolean }) => void;
}) {
  const [selectedTask, setSelectedTask] = useState(taskOptions[0] ?? 'NOS-142');
  const [selectedProjectId, setSelectedProjectId] = useState(projectOptions[0]?.id ?? '');
  const [billable, setBillable] = useState(true);

  const formatted = [
    Math.floor(seconds / 3600),
    Math.floor((seconds % 3600) / 60),
    seconds % 60,
  ]
    .map((n) => String(n).padStart(2, '0'))
    .join(':');

  return (
    <section className="c">
      <h3>Task timer · {selectedTask}</h3>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr auto', gap: 6, marginBottom: 10 }}>
        <select
          aria-label="Timer task"
          value={selectedTask}
          onChange={(e) => setSelectedTask(e.target.value)}
        >
          {(taskOptions.length ? taskOptions : ['NOS-142']).map((code) => (
            <option key={code} value={code}>
              {code}
            </option>
          ))}
        </select>
        <select
          aria-label="Timer project"
          value={selectedProjectId}
          onChange={(e) => setSelectedProjectId(e.target.value)}
        >
          <option value="">All projects</option>
          {projectOptions.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        <button
          type="button"
          className={`chip${billable ? ' on' : ''}`}
          onClick={() => setBillable((b) => !b)}
        >
          {billable ? 'Billable' : 'R&D / Non-bill'}
        </button>
      </div>
      <div className="tm">
        <b>{formatted}</b>
        <button
          type="button"
          className="pb"
          onClick={() =>
            onToggle({
              taskCode: selectedTask,
              projectId: selectedProjectId || undefined,
              billable,
            })
          }
        >
          {running ? '❚❚ Stop & Log' : '▶ Start'}
        </button>
        <span className="bg">{billable ? 'Billable' : 'Internal'}</span>
      </div>
    </section>
  );
}
