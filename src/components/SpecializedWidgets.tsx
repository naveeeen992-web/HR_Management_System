import { useEffect, useMemo, useState } from 'react';
import { ACCESS_META, RBAC_MODULES, ROLES } from '../data/rbac';
import type {
  AccessLevel,
  AuditLogDetailItem,
  AutomationRuleItem,
  BackupSnapshotItem,
  BrandAssetItem,
  MomItem,
  SopDetailItem,
  WikiDiffResult,
  WikiPageItem,
  WikiRevisionItem,
} from '../types/nuvamos';
import { formatInr, hashString } from '../utils/format';
import { Badge } from './Badge';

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
  onOpenCustomRoleModal,
  onToast,
}: {
  matrix: Record<string, AccessLevel[]>;
  onCycleCell: (role: string, moduleIdx: number, next: AccessLevel) => void;
  onOpenCustomRoleModal?: () => void;
  onToast: (msg: string) => void;
}) {
  const customKeys = Object.keys(matrix).filter((r) => !(ROLES as string[]).includes(r));
  const displayRoles = [...ROLES.filter((r) => r !== 'Admin'), ...customKeys];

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
                <th key={role}>
                  {role}
                  {customKeys.includes(role) && (
                    <span className="bg wn" style={{ marginLeft: 4, fontSize: 10 }}>
                      Custom
                    </span>
                  )}
                </th>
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
                  const val = matrix[role]?.[modIdx] ?? 'N';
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
          onClick={() => {
            if (onOpenCustomRoleModal) onOpenCustomRoleModal();
            else onToast('Custom role builder ready');
          }}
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
  rules = [],
  onToast,
  onCreateRule,
  onUpdateRule,
  onDeleteRule,
  onTestRule,
}: {
  rules?: AutomationRuleItem[];
  onToast: (msg: string) => void;
  onCreateRule?: (payload: {
    name: string;
    trigger_event: string;
    condition_expr: string;
    action_expr: string;
  }) => Promise<void> | void;
  onUpdateRule?: (
    ruleId: string,
    payload: {
      name?: string;
      trigger_event?: string;
      condition_expr?: string;
      action_expr?: string;
      is_active?: boolean;
    },
  ) => Promise<void> | void;
  onDeleteRule?: (ruleId: string) => Promise<void> | void;
  onTestRule?: (ruleId?: string) => void;
}) {
  const [selectedId, setSelectedId] = useState<string>(() => rules[0]?.id ?? 'new');
  const [name, setName] = useState(rules[0]?.name ?? 'Overdue invoice auto-reminder');
  const [trigger, setTrigger] = useState(rules[0]?.trigger_event ?? 'Invoice becomes overdue');
  const [condition, setCondition] = useState(rules[0]?.condition_expr ?? 'Overdue > 7 days');
  const [action, setAction] = useState(rules[0]?.action_expr ?? 'Email client + notify Founder');
  const [active, setActive] = useState<boolean>(rules[0]?.is_active ?? true);

  const loadRule = (ruleId: string) => {
    setSelectedId(ruleId);
    if (ruleId === 'new') {
      setName('');
      setTrigger('Invoice becomes overdue');
      setCondition('Overdue > 7 days');
      setAction('Email client + notify Founder');
      setActive(true);
      return;
    }
    const found = rules.find((r) => r.id === ruleId);
    if (found) {
      setName(found.name);
      setTrigger(found.trigger_event);
      setCondition(found.condition_expr);
      setAction(found.action_expr);
      setActive(found.is_active);
    }
  };

  useEffect(() => {
    if (selectedId !== 'new') {
      const found = rules.find((r) => r.id === selectedId);
      if (!found && rules[0]) {
        loadRule(rules[0].id);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rules.length]);

  const handleSave = async () => {
    const cleanName = name.trim() || `${trigger} Rule`;
    if (selectedId === 'new' || !rules.some((r) => r.id === selectedId)) {
      if (onCreateRule) {
        await onCreateRule({
          name: cleanName,
          trigger_event: trigger.trim(),
          condition_expr: condition.trim(),
          action_expr: action.trim(),
        });
      } else {
        onToast(`Rule "${cleanName}" saved`);
      }
    } else if (onUpdateRule) {
      await onUpdateRule(selectedId, {
        name: cleanName,
        trigger_event: trigger.trim(),
        condition_expr: condition.trim(),
        action_expr: action.trim(),
        is_active: active,
      });
    } else {
      onToast(`Rule "${cleanName}" updated`);
    }
  };

  return (
    <section className="c full">
      <div className="th">
        <h3>Rule builder · Trigger → Condition → Action</h3>
        <div className="ch">
          {rules.map((r) => (
            <button
              key={r.id}
              type="button"
              className={`chip${selectedId === r.id ? ' on' : ''}`}
              onClick={() => loadRule(r.id)}
            >
              {r.name}
            </button>
          ))}
          <button
            type="button"
            className={`chip${selectedId === 'new' ? ' on' : ''}`}
            onClick={() => loadRule('new')}
          >
            ＋ New Rule
          </button>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 10, marginBottom: 10 }}>
        <label style={{ fontSize: 12, fontWeight: 600 }}>
          Rule Name
          <input value={name} placeholder="e.g., SLA Escalation Alert" onChange={(e) => setName(e.target.value)} />
        </label>
        <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5, paddingTop: 18 }}>
          <input
            type="checkbox"
            checked={active}
            onChange={(e) => setActive(e.target.checked)}
            style={{ width: 'auto', margin: 0 }}
          />
          Rule Active ({active ? 'Enabled' : 'Paused'})
        </label>
      </div>

      <div className="rl">
        <div>
          <small>WHEN</small>
          <input value={trigger} onChange={(e) => setTrigger(e.target.value)} style={{ marginTop: 4 }} />
        </div>
        <i>→</i>
        <div>
          <small>IF</small>
          <input value={condition} onChange={(e) => setCondition(e.target.value)} style={{ marginTop: 4 }} />
        </div>
        <i>→</i>
        <div>
          <small>THEN</small>
          <input value={action} onChange={(e) => setAction(e.target.value)} style={{ marginTop: 4 }} />
        </div>
      </div>
      <div className="row">
        <button type="button" className="pb" onClick={() => void handleSave()}>
          {selectedId === 'new' ? 'Create & Save rule' : 'Save rule'}
        </button>
        <button
          type="button"
          className="sec"
          onClick={() => {
            if (onTestRule) onTestRule(selectedId !== 'new' ? selectedId : undefined);
            else onToast('Dry run executed');
          }}
        >
          Test run
        </button>
        {selectedId !== 'new' && onDeleteRule && (
          <button
            type="button"
            className="sec"
            style={{ color: 'var(--bd)' }}
            onClick={async () => {
              await onDeleteRule(selectedId);
              loadRule('new');
            }}
          >
            Delete rule
          </button>
        )}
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

export function WikiView({
  pages,
  onSearchWiki,
  onCreateWiki,
  onUpdateWiki,
  onFetchRevisions,
  onFetchDiff,
}: {
  pages: WikiPageItem[];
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
  onFetchRevisions?: (slug: string) => Promise<WikiRevisionItem[]>;
  onFetchDiff?: (slug: string, fromVer?: number, toVer?: number) => Promise<WikiDiffResult>;
}) {
  const [activeId, setActiveId] = useState<string>('');
  const [mode, setMode] = useState<'read' | 'edit' | 'diff' | 'new'>('read');
  const [searchQ, setSearchQ] = useState('');
  const [searchResults, setSearchResults] = useState<WikiPageItem[] | null>(null);
  const [editTitle, setEditTitle] = useState('');
  const [editSection, setEditSection] = useState('');
  const [editBody, setEditBody] = useState('');
  const [editCode, setEditCode] = useState('');
  const [editSummary, setEditSummary] = useState('Updated documentation');
  const [newSlug, setNewSlug] = useState('');
  const [revisions, setRevisions] = useState<WikiRevisionItem[]>([]);
  const [diffData, setDiffData] = useState<WikiDiffResult | null>(null);

  const displayPages = searchResults ?? pages;
  const page = displayPages.find((p) => p.id === activeId) ?? displayPages[0] ?? pages[0];

  useEffect(() => {
    if (page && mode === 'edit') {
      setEditTitle(page.title);
      setEditSection(page.section);
      setEditBody(page.body);
      setEditCode(page.code);
      setEditSummary('Updated documentation');
    }
  }, [page, mode]);

  if (pages.length === 0 && mode !== 'new') {
    return (
      <section className="c full">
        <div className="th">
          <h3>Company Wiki</h3>
          {onCreateWiki && (
            <button type="button" className="pb" style={{ fontSize: 12, padding: '4px 10px' }} onClick={() => setMode('new')}>
              + New Page
            </button>
          )}
        </div>
        <div style={{ color: 'var(--mu)', fontSize: 12.5 }}>No wiki pages found in database.</div>
      </section>
    );
  }

  return (
    <section className="c full">
      <div className="th" style={{ flexWrap: 'wrap', gap: 8 }}>
        <h3>
          Company Wiki · {page ? `${page.section} / ${page.title}` : 'New Page'}
        </h3>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
          <input
            placeholder="Full-text search (GIN)…"
            value={searchQ}
            style={{ width: 170, fontSize: 12, padding: '4px 8px' }}
            onChange={async (e) => {
              const val = e.target.value;
              setSearchQ(val);
              if (!val.trim()) {
                setSearchResults(null);
                return;
              }
              if (onSearchWiki) {
                const res = await onSearchWiki(val.trim());
                if (Array.isArray(res)) setSearchResults(res);
              }
            }}
          />
          {(['read', 'edit', 'diff'] as const).map((m) => (
            <button
              key={m}
              type="button"
              className={`chip${mode === m ? ' on' : ''}`}
              onClick={async () => {
                setMode(m);
                if (m === 'diff' && page) {
                  if (onFetchRevisions) {
                    const revs = await onFetchRevisions(page.id).catch(() => []);
                    setRevisions(revs);
                  }
                  if (onFetchDiff) {
                    const df = await onFetchDiff(page.id).catch(() => null);
                    setDiffData(df);
                  }
                }
              }}
            >
              {m === 'read' ? 'Read' : m === 'edit' ? 'Edit Markdown' : 'Version Diff'}
            </button>
          ))}
          {onCreateWiki && (
            <button
              type="button"
              className={`chip${mode === 'new' ? ' on' : ''}`}
              onClick={() => {
                setNewSlug('');
                setEditTitle('');
                setEditSection('Engineering');
                setEditBody('');
                setEditCode('');
                setMode('new');
              }}
            >
              + New Page
            </button>
          )}
        </div>
      </div>

      <div className="wk">
        <ul>
          <li>▾ Documentation</li>
          {displayPages.map((p) => (
            <li
              key={p.id}
              className={page && p.id === page.id && mode !== 'new' ? 'on' : ''}
              onClick={() => {
                setActiveId(p.id);
                if (mode === 'new') setMode('read');
              }}
            >
              &nbsp;&nbsp;{p.title}
            </li>
          ))}
        </ul>

        <div>
          {mode === 'read' && page && (
            <>
              <h2 style={{ margin: '0 0 6px' }}>{page.title}</h2>
              <small style={{ color: 'var(--mu)' }}>{page.meta}</small>
              <p style={{ whiteSpace: 'pre-wrap' }}>{page.body}</p>
              {page.code && <pre>{page.code}</pre>}
            </>
          )}

          {mode === 'edit' && page && onUpdateWiki && (
            <div className="fm">
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                <label>
                  Page Title
                  <input value={editTitle} onChange={(e) => setEditTitle(e.target.value)} />
                </label>
                <label>
                  Section
                  <input value={editSection} onChange={(e) => setEditSection(e.target.value)} />
                </label>
              </div>
              <label>
                Markdown Body
                <textarea rows={5} value={editBody} onChange={(e) => setEditBody(e.target.value)} />
              </label>
              <label>
                Code Snippet
                <textarea
                  rows={3}
                  style={{ fontFamily: 'monospace' }}
                  value={editCode}
                  onChange={(e) => setEditCode(e.target.value)}
                />
              </label>
              <label>
                Revision Summary
                <input value={editSummary} onChange={(e) => setEditSummary(e.target.value)} />
              </label>
              <button
                type="button"
                className="pb"
                style={{ marginTop: 8 }}
                onClick={async () => {
                  await onUpdateWiki(page.id, {
                    title: editTitle,
                    section: editSection,
                    body: editBody,
                    code_snippet: editCode,
                    change_summary: editSummary,
                  });
                  setMode('read');
                }}
              >
                Publish New Revision
              </button>
            </div>
          )}

          {mode === 'new' && onCreateWiki && (
            <div className="fm">
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 8 }}>
                <label>
                  Slug
                  <input placeholder="security-sop" value={newSlug} onChange={(e) => setNewSlug(e.target.value)} />
                </label>
                <label>
                  Title
                  <input placeholder="Security Guidelines" value={editTitle} onChange={(e) => setEditTitle(e.target.value)} />
                </label>
                <label>
                  Section
                  <input value={editSection} onChange={(e) => setEditSection(e.target.value)} />
                </label>
              </div>
              <label>
                Markdown Body
                <textarea rows={5} value={editBody} onChange={(e) => setEditBody(e.target.value)} />
              </label>
              <label>
                Code Snippet
                <textarea rows={3} style={{ fontFamily: 'monospace' }} value={editCode} onChange={(e) => setEditCode(e.target.value)} />
              </label>
              <button
                type="button"
                className="pb"
                style={{ marginTop: 8 }}
                onClick={async () => {
                  if (!newSlug.trim() || !editTitle.trim()) return;
                  await onCreateWiki({
                    slug: newSlug.trim().toLowerCase().replace(/\s+/g, '-'),
                    section: editSection.trim() || 'Engineering',
                    title: editTitle.trim(),
                    body: editBody.trim() || 'Documentation pending.',
                    code_snippet: editCode,
                  });
                  setMode('read');
                }}
              >
                Create Wiki Page (v1)
              </button>
            </div>
          )}

          {mode === 'diff' && page && (
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                <b>Revision History ({revisions.length} snapshots)</b>
                {diffData && (
                  <small style={{ color: 'var(--mu)' }}>
                    v{diffData.from_version} → v{diffData.to_version} · {diffData.edited_by} ({diffData.change_summary})
                  </small>
                )}
              </div>
              {diffData ? (
                <div style={{ border: '1px solid var(--ln)', borderRadius: 8, overflow: 'hidden', fontFamily: 'monospace', fontSize: 12 }}>
                  {diffData.lines.map((ln, idx) => (
                    <div
                      key={idx}
                      style={{
                        padding: '2px 8px',
                        background:
                          ln.kind === 'add'
                            ? 'rgba(23, 182, 160, 0.14)'
                            : ln.kind === 'del'
                              ? 'rgba(220, 68, 55, 0.14)'
                              : 'transparent',
                        color: ln.kind === 'meta' ? 'var(--mu)' : 'var(--tx)',
                      }}
                    >
                      {ln.kind === 'add' ? '+ ' : ln.kind === 'del' ? '- ' : '  '}
                      {ln.text}
                    </div>
                  ))}
                  {diffData.lines.length === 0 && (
                    <div style={{ padding: 10, color: 'var(--mu)' }}>No differences between selected revisions.</div>
                  )}
                </div>
              ) : (
                <div style={{ color: 'var(--mu)', fontSize: 12 }}>Only 1 revision exists for this page so far.</div>
              )}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

export function SopDirectory({
  sops,
  onConfirmRead,
  onCreateSop,
}: {
  sops: SopDetailItem[];
  onConfirmRead?: (sopId: string) => Promise<void> | void;
  onCreateSop?: (payload: { title: string; department: string; department_steps: string; content_markdown: string }) => Promise<void> | void;
}) {
  const [newOpen, setNewOpen] = useState(false);
  const [title, setTitle] = useState('');
  const [dept, setDept] = useState('Engineering');
  const [stepsLabel, setStepsLabel] = useState('Engineering · 5 steps');
  const [bodyMd, setBodyMd] = useState('');

  const grouped = useMemo(() => {
    const map = new Map<string, SopDetailItem[]>();
    for (const s of sops) {
      const d = s.department || 'General';
      const arr = map.get(d) ?? [];
      arr.push(s);
      map.set(d, arr);
    }
    return Array.from(map.entries());
  }, [sops]);

  return (
    <section className="c full">
      <div className="th">
        <h3>Standard Operating Procedures (Department Read-Confirmation Tracker)</h3>
        {onCreateSop && (
          <button type="button" className="sec" style={{ fontSize: 12, padding: '4px 10px' }} onClick={() => setNewOpen((v) => !v)}>
            {newOpen ? 'Cancel' : '+ Add SOP'}
          </button>
        )}
      </div>

      {newOpen && onCreateSop && (
        <div className="fm" style={{ marginBottom: 14, padding: 12, border: '1px solid var(--ln)', borderRadius: 8 }}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 8 }}>
            <input placeholder="SOP Title" value={title} onChange={(e) => setTitle(e.target.value)} />
            <input placeholder="Department" value={dept} onChange={(e) => setDept(e.target.value)} />
            <input placeholder="e.g. Engineering · 6 steps" value={stepsLabel} onChange={(e) => setStepsLabel(e.target.value)} />
          </div>
          <textarea rows={3} placeholder="Markdown steps..." style={{ marginTop: 8 }} value={bodyMd} onChange={(e) => setBodyMd(e.target.value)} />
          <button
            type="button"
            className="pb"
            style={{ marginTop: 8 }}
            onClick={async () => {
              if (!title.trim()) return;
              await onCreateSop({
                title: title.trim(),
                department: dept.trim() || 'Engineering',
                department_steps: stepsLabel.trim() || `${dept} · 5 steps`,
                content_markdown: bodyMd.trim(),
              });
              setTitle('');
              setBodyMd('');
              setNewOpen(false);
            }}
          >
            Publish SOP
          </button>
        </div>
      )}

      <div style={{ display: 'grid', gap: 14 }}>
        {grouped.map(([department, items]) => (
          <div key={department}>
            <small style={{ color: 'var(--mu)', fontWeight: 700, textTransform: 'uppercase' }}>{department}</small>
            <div style={{ display: 'grid', gap: 8, marginTop: 6 }}>
              {items.map((sop) => (
                <div key={sop.id} style={{ border: '1px solid var(--ln)', borderRadius: 8, padding: 12 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
                    <div>
                      <b>{sop.title}</b>{' '}
                      <small style={{ color: 'var(--mu)' }}>({sop.department_steps})</small>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <Badge value={sop.read_stats} />
                      {onConfirmRead && (
                        <button
                          type="button"
                          className={sop.confirmed_by_me ? 'sec' : 'pb'}
                          style={{ fontSize: 12, padding: '4px 10px' }}
                          onClick={() => onConfirmRead(sop.id)}
                        >
                          {sop.confirmed_by_me ? '✓ Read Confirmed' : 'Confirm Read'}
                        </button>
                      )}
                    </div>
                  </div>
                  {sop.content_markdown && (
                    <div style={{ marginTop: 6, fontSize: 12.5, color: 'var(--mu)', whiteSpace: 'pre-wrap' }}>
                      {sop.content_markdown}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

export function MomWorkspace({
  moms,
  onCreateMom,
  onToggleMom,
  onConvertTask,
}: {
  moms: MomItem[];
  onCreateMom?: (payload: {
    meeting_title: string;
    attendees: string;
    agenda_notes: string;
    actions: { action_text: string; owner_name: string; done: boolean }[];
  }) => Promise<void> | void;
  onToggleMom?: (actionId: string, done: boolean) => Promise<void> | void;
  onConvertTask?: (actionId: string) => Promise<void> | void;
}) {
  const [newOpen, setNewOpen] = useState(false);
  const [meetingTitle, setMeetingTitle] = useState('Weekly Engineering Sync');
  const [attendees, setAttendees] = useState('Vikram, Karthik R, Divya S');
  const [agenda, setAgenda] = useState('');
  const [actionText, setActionText] = useState('');
  const [owner, setOwner] = useState('Divya S');

  return (
    <section className="c full">
      <div className="th">
        <h3>Structured Meeting Minutes (MoM) → Sprint Task Converter</h3>
        {onCreateMom && (
          <button type="button" className="sec" style={{ fontSize: 12, padding: '4px 10px' }} onClick={() => setNewOpen((v) => !v)}>
            {newOpen ? 'Cancel' : '+ New Meeting Minute'}
          </button>
        )}
      </div>

      {newOpen && onCreateMom && (
        <div className="fm" style={{ marginBottom: 14, padding: 12, border: '1px solid var(--ln)', borderRadius: 8 }}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
            <input placeholder="Meeting Title" value={meetingTitle} onChange={(e) => setMeetingTitle(e.target.value)} />
            <input placeholder="Attendees" value={attendees} onChange={(e) => setAttendees(e.target.value)} />
          </div>
          <input placeholder="Agenda & discussion summary" style={{ marginTop: 8 }} value={agenda} onChange={(e) => setAgenda(e.target.value)} />
          <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 8, marginTop: 8 }}>
            <input placeholder="Action Item" value={actionText} onChange={(e) => setActionText(e.target.value)} />
            <input placeholder="Owner" value={owner} onChange={(e) => setOwner(e.target.value)} />
          </div>
          <button
            type="button"
            className="pb"
            style={{ marginTop: 8 }}
            onClick={async () => {
              if (!meetingTitle.trim() || !actionText.trim()) return;
              await onCreateMom({
                meeting_title: meetingTitle.trim(),
                attendees: attendees.trim(),
                agenda_notes: agenda.trim(),
                actions: [{ action_text: actionText.trim(), owner_name: owner.trim() || 'Karthik R', done: false }],
              });
              setActionText('');
              setAgenda('');
              setNewOpen(false);
            }}
          >
            Save MoM &amp; Action Item
          </button>
        </div>
      )}

      <div style={{ display: 'grid', gap: 8 }}>
        {moms.map((m) => (
          <div key={m.id} className="kv" style={{ alignItems: 'center', gap: 10 }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: 8, margin: 0, cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={m.done}
                onChange={(e) => onToggleMom?.(m.id, e.target.checked)}
                style={{ width: 'auto', marginTop: 0 }}
              />
              <span>
                <b>{m.action_text}</b>{' '}
                <small style={{ color: 'var(--mu)' }}>
                  ({m.meeting_title} · {m.owner_name})
                </small>
              </span>
            </label>
            <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
              {m.converted_task_code ? (
                <Badge value={m.converted_task_code} />
              ) : (
                onConvertTask && (
                  <button
                    type="button"
                    className="sec"
                    style={{ fontSize: 11, padding: '3px 8px' }}
                    onClick={() => onConvertTask(m.id)}
                  >
                    → Sprint Task
                  </button>
                )
              )}
            </div>
          </div>
        ))}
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

export function BrandKit({
  brandAssets = [],
  onDownloadAsset,
  onToast,
}: {
  brandAssets?: BrandAssetItem[];
  onDownloadAsset?: (asset: BrandAssetItem) => void;
  onToast: (msg: string) => void;
}) {
  return (
    <section className="c full">
      <h3>Brand kit · swatches &amp; downloadable assets</h3>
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
      {brandAssets.length > 0 && (
        <div className="cds" style={{ marginTop: 16 }}>
          {brandAssets.map((ba) => (
            <div
              key={ba.id}
              className="cdi"
              onClick={() => onDownloadAsset?.(ba)}
            >
              <i className="av">{ba.format_label.slice(0, 3)}</i>
              <b>{ba.asset_name}</b>
              <small>{ba.description}</small>
              <small>{ba.hex_or_meta} · {ba.file_size_label}</small>
              <Badge value={`⇩ ${ba.format_label}`} />
            </div>
          ))}
        </div>
      )}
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

export function WebhookTestConsole({
  onTestWebhook,
}: {
  onTestWebhook?: (payload: {
    provider: string;
    event_name: string;
    target_url?: string;
    payload?: Record<string, unknown>;
  }) => Promise<{ status: string; signature: string; latency_ms: number; mode: string } | void>;
}) {
  const [provider, setProvider] = useState('VisionGate API');
  const [eventName, setEventName] = useState('attendance.checkin.test');
  const [targetUrl, setTargetUrl] = useState('');
  const [jsonBody, setJsonBody] = useState('{"employee_code": "EMP-01", "bssid": "aa:bb:cc:dd:ee:01"}');
  const [lastResult, setLastResult] = useState<{ status: string; signature: string; latency_ms: number; mode: string } | null>(null);
  const [sending, setSending] = useState(false);

  return (
    <section className="c full">
      <div className="th">
        <h3>Webhook Test Console · HMAC-SHA256 Signed Probe</h3>
        {lastResult && <span className="bg ok">{lastResult.status} · {lastResult.latency_ms}ms</span>}
      </div>
      <div className="fm" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1.5fr', gap: 10 }}>
        <label>
          Provider
          <select value={provider} onChange={(e) => setProvider(e.target.value)}>
            <option value="VisionGate API">VisionGate API</option>
            <option value="Razorpay / UPI">Razorpay / UPI</option>
            <option value="GitHub">GitHub</option>
            <option value="WhatsApp Cloud">WhatsApp Cloud</option>
            <option value="Custom Webhook">Custom Webhook</option>
          </select>
        </label>
        <label>
          Event Name
          <input value={eventName} onChange={(e) => setEventName(e.target.value)} />
        </label>
        <label>
          Target URL (optional — blank runs signed loopback)
          <input
            value={targetUrl}
            placeholder="https://hooks.example.com/nuvam"
            onChange={(e) => setTargetUrl(e.target.value)}
          />
        </label>
      </div>
      <label style={{ display: 'block', fontSize: 12, fontWeight: 600, marginTop: 8 }}>
        Test JSON Payload
        <textarea rows={2} value={jsonBody} onChange={(e) => setJsonBody(e.target.value)} />
      </label>
      <div className="row" style={{ marginTop: 10, justifyContent: 'space-between', alignItems: 'center' }}>
        <button
          type="button"
          className="pb"
          disabled={sending}
          onClick={async () => {
            if (!onTestWebhook) return;
            setSending(true);
            try {
              let parsed: Record<string, unknown> = {};
              try {
                parsed = JSON.parse(jsonBody || '{}');
              } catch {
                parsed = { raw: jsonBody };
              }
              const res = await onTestWebhook({
                provider,
                event_name: eventName.trim() || 'webhook.test',
                target_url: targetUrl.trim() || undefined,
                payload: parsed,
              });
              if (res) setLastResult(res);
            } finally {
              setSending(false);
            }
          }}
        >
          {sending ? 'Dispatching...' : 'Send Test Webhook'}
        </button>
        {lastResult && (
          <code style={{ fontSize: 11, color: 'var(--mu)' }}>
            {lastResult.mode} · {lastResult.signature.slice(0, 26)}...
          </code>
        )}
      </div>
    </section>
  );
}

export function AuditStreamPanel({
  auditDetails,
  auditIds,
  onFilterAuditLogs,
  onSelectAuditEntry,
}: {
  auditDetails: Record<string, AuditLogDetailItem>;
  auditIds: string[];
  onFilterAuditLogs?: (params: { module?: string; q?: string }) => Promise<AuditLogDetailItem[] | void>;
  onSelectAuditEntry: (entry: AuditLogDetailItem) => void;
}) {
  const [modFilter, setModFilter] = useState('All');
  const [query, setQuery] = useState('');
  const [remoteRows, setRemoteRows] = useState<AuditLogDetailItem[] | null>(null);

  const items = useMemo(() => {
    if (remoteRows) return remoteRows;
    const base = auditIds.map((id) => auditDetails[id]).filter(Boolean);
    return base.filter((a) => {
      if (modFilter !== 'All' && !a.module.toLowerCase().includes(modFilter.toLowerCase())) return false;
      if (query.trim()) {
        const q = query.trim().toLowerCase();
        return (
          a.actor_name.toLowerCase().includes(q) ||
          a.action.toLowerCase().includes(q) ||
          a.entity_id.toLowerCase().includes(q) ||
          a.module.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [remoteRows, auditIds, auditDetails, modFilter, query]);

  return (
    <section className="c full">
      <div className="th">
        <h3>Immutable JSON-diff Audit Stream · click any row for diff</h3>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
          <select
            aria-label="Filter audit module"
            value={modFilter}
            onChange={(e) => {
              const v = e.target.value;
              setModFilter(v);
              if (onFilterAuditLogs) {
                void onFilterAuditLogs({ module: v, q: query }).then((r) => {
                  if (Array.isArray(r)) setRemoteRows(r);
                });
              }
            }}
            style={{ width: 135, padding: '4px 8px', fontSize: 12 }}
          >
            {['All', 'Admin', 'Finance', 'Projects', 'HRMS', 'CRM', 'Compliance', 'IT & DevOps', 'Knowledge Base', 'Internships'].map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
          <input
            value={query}
            placeholder="Filter actor, action, entity..."
            onChange={(e) => {
              setQuery(e.target.value);
              if (!e.target.value.trim()) setRemoteRows(null);
            }}
            style={{ width: 185, padding: '4px 8px', fontSize: 12 }}
          />
          {onFilterAuditLogs && (
            <button
              type="button"
              className="sec"
              style={{ padding: '4px 10px', fontSize: 12 }}
              onClick={async () => {
                const res = await onFilterAuditLogs({ module: modFilter, q: query });
                if (Array.isArray(res)) setRemoteRows(res);
              }}
            >
              Query DB
            </button>
          )}
        </div>
      </div>
      <div className="tw">
        <table>
          <thead>
            <tr>
              <th>Timestamp</th>
              <th>Actor</th>
              <th>IP</th>
              <th>Module</th>
              <th>Action</th>
              <th>Entity</th>
              <th>Diff</th>
            </tr>
          </thead>
          <tbody>
            {items.map((a) => (
              <tr key={a.id} onClick={() => onSelectAuditEntry(a)}>
                <td>{a.timestamp}</td>
                <td>{a.actor_name}</td>
                <td>{a.ip_address}</td>
                <td>
                  <Badge value={a.module} />
                </td>
                <td>{a.action}</td>
                <td>{a.entity_id}</td>
                <td>
                  <span className={`bg ${a.old_values || a.new_values ? 'ok' : ''}`}>
                    {a.old_values && a.new_values ? 'Old / New' : a.new_values ? '+ New' : 'View'}
                  </span>
                </td>
              </tr>
            ))}
            {items.length === 0 && (
              <tr>
                <td colSpan={7} style={{ color: 'var(--mu)', textAlign: 'center' }}>
                  No audit events match this filter.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function BackupHealthConsole({
  snapshots,
  onTriggerBackup,
}: {
  snapshots: BackupSnapshotItem[];
  onTriggerBackup?: () => Promise<void> | void;
}) {
  const [running, setRunning] = useState(false);

  return (
    <section className="c full">
      <div className="th">
        <h3>Encrypted DB Snapshots &amp; Restore Checksum Verification</h3>
        {onTriggerBackup && (
          <button
            type="button"
            className="pb"
            style={{ padding: '5px 12px', fontSize: 12 }}
            disabled={running}
            onClick={async () => {
              setRunning(true);
              try {
                await onTriggerBackup();
              } finally {
                setRunning(false);
              }
            }}
          >
            {running ? 'Running Dump & Verify...' : '⟳ Run Backup + Verify Checksum'}
          </button>
        )}
      </div>
      <div className="tw">
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>Engine</th>
              <th>Size</th>
              <th>SHA-256 Checksum</th>
              <th>Tables Verified</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {snapshots.map((b) => (
              <tr key={b.id}>
                <td>{b.created_at}</td>
                <td>{b.engine}</td>
                <td>{(b.size_bytes / 1024).toFixed(1)} KB</td>
                <td>
                  <code style={{ fontSize: 11 }}>{b.sha256_checksum.slice(0, 16)}…</code>
                </td>
                <td>{b.tables_verified} tables</td>
                <td>
                  <Badge value={b.restore_verified ? 'Verified' : b.status} />
                </td>
              </tr>
            ))}
            {snapshots.length === 0 && (
              <tr>
                <td colSpan={6} style={{ color: 'var(--mu)', textAlign: 'center' }}>
                  No backup snapshots recorded yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
