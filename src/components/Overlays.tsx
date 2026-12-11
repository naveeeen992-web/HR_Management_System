import { useEffect, useRef, useState } from 'react';
import type { ApprovalCommentEntry, DrawerState } from '../types/nuvamos';
import { Badge } from './Badge';

export interface CommandItem {
  label: string;
  category: string;
  action: () => void;
}

export function SlideOverDrawer({
  drawer,
  onClose,
  onToast,
  onApproveAction,
  onCreateSubmit,
  onAddComment,
  onEscalate,
  onRecordPayment,
  onCreditNote,
  onDownloadDocument,
  onRunPayroll,
  onSignoffMilestone,
  onDecideCr,
  onUpdateBugStatus,
  onSignoffRelease,
  onSaveTaskPr,
  onAddTaskComment,
}: {
  drawer: DrawerState | null;
  onClose: () => void;
  onToast: (msg: string) => void;
  onApproveAction: (tableId: string, rowIndex: number, status: 'Approved' | 'Rejected') => void;
  onCreateSubmit: (formType: string, title: string, costCenter: string, amountOrDate: string) => void;
  onAddComment?: (itemId: string, comment: string) => Promise<void> | void;
  onEscalate?: (payload: {
    entity_type: 'milestone' | 'project' | 'task';
    entity_title: string;
    project_name: string;
    note: string;
    severity: 'Amber' | 'Red';
  }) => Promise<void> | void;
  onRecordPayment?: (
    invoiceId: string,
    payload: { amount: number; payment_mode: 'UPI' | 'NEFT' | 'RTGS' | 'CHEQUE'; utr_reference?: string },
  ) => Promise<void> | void;
  onCreditNote?: (invoiceId: string, payload: { reason: string; subtotal: number }) => Promise<void> | void;
  onDownloadDocument?: (kind: 'invoice' | 'payslip' | 'grant-csv' | 'gst-pack', id?: string) => Promise<void> | void;
  onRunPayroll?: (periodLabel: string) => Promise<void> | void;
  onSignoffMilestone?: (milestoneId: string) => Promise<void> | void;
  onDecideCr?: (crId: string, decision: 'Approved' | 'Rejected') => Promise<void> | void;
  onUpdateBugStatus?: (bugId: string, status: 'Open' | 'In Progress' | 'Resolved' | 'Done') => Promise<void> | void;
  onSignoffRelease?: (releaseId: string, notes: string) => Promise<void> | void;
  onSaveTaskPr?: (taskCode: string, prUrl: string) => Promise<void> | void;
  onAddTaskComment?: (taskCode: string, body: string) => Promise<void> | void;
}) {
  const [title, setTitle] = useState('');
  const [costCenter, setCostCenter] = useState('VisionGate');
  const [amountOrDate, setAmountOrDate] = useState('');
  const [notes, setNotes] = useState('');
  const [commentOpen, setCommentOpen] = useState(false);
  const [commentText, setCommentText] = useState('');
  const [localComments, setLocalComments] = useState<ApprovalCommentEntry[]>([]);
  const [escalateOpen, setEscalateOpen] = useState(false);
  const [escalateNote, setEscalateNote] = useState('');
  const [escalateSeverity, setEscalateSeverity] = useState<'Red' | 'Amber'>('Red');
  const [payOpen, setPayOpen] = useState(false);
  const [payAmount, setPayAmount] = useState('');
  const [payMode, setPayMode] = useState<'UPI' | 'NEFT' | 'RTGS' | 'CHEQUE'>('NEFT');
  const [payUtr, setPayUtr] = useState('');
  const [cnOpen, setCnOpen] = useState(false);
  const [cnReason, setCnReason] = useState('Scope adjustment');
  const [cnSubtotal, setCnSubtotal] = useState('');
  const [taskPrInput, setTaskPrInput] = useState('');
  const [relSignoffNotes, setRelSignoffNotes] = useState('Production UAT signed off cleanly.');

  useEffect(() => {
    if (drawer?.type === 'form') {
      setTitle(drawer.formTitle ?? '');
      setCostCenter('VisionGate');
      setAmountOrDate('');
      setNotes('');
    }
    setCommentOpen(false);
    setCommentText('');
    setLocalComments(drawer?.comments ?? []);
    setEscalateOpen(false);
    setEscalateNote('');
    setEscalateSeverity('Red');
    setPayOpen(false);
    setPayAmount('');
    setPayMode('NEFT');
    setPayUtr('');
    setCnOpen(false);
    setCnReason('Scope adjustment');
    setCnSubtotal('');
    setTaskPrInput(drawer?.taskPrUrl ?? '');
    setRelSignoffNotes('Production UAT signed off cleanly.');
  }, [drawer]);

  return (
    <aside className={`dw${drawer?.open ? ' open' : ''}`} aria-hidden={!drawer?.open}>
      {drawer && (
        <>
          <header>
            <h2>{drawer.title}</h2>
            <button type="button" className="ib" onClick={onClose} aria-label="Close drawer">
              ✕
            </button>
          </header>
          <div className="db">
            {drawer.type === 'form' ? (
              <form
                className="fm"
                onSubmit={(e) => {
                  e.preventDefault();
                  onCreateSubmit(drawer.formTitle ?? drawer.title, title, costCenter, amountOrDate);
                }}
              >
                <label>
                  Title
                  <input value={title} onChange={(e) => setTitle(e.target.value)} required />
                </label>
                <label>
                  Project / cost center
                  <select value={costCenter} onChange={(e) => setCostCenter(e.target.value)}>
                    <option value="VisionGate">VisionGate</option>
                    <option value="COXBIT Portal">COXBIT Portal</option>
                    <option value="Overhead">Overhead</option>
                  </select>
                </label>
                <label>
                  Amount / date
                  <input
                    type="text"
                    placeholder="₹ or date"
                    value={amountOrDate}
                    onChange={(e) => setAmountOrDate(e.target.value)}
                  />
                </label>
                <label>
                  Notes
                  <textarea
                    rows={3}
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                  />
                </label>
                <div className="row">
                  <button type="submit" className="pb">
                    Create
                  </button>
                  <button type="button" className="sec" onClick={onClose}>
                    Cancel
                  </button>
                </div>
              </form>
            ) : (
              <>
                {drawer.kv?.map((item) => (
                  <div className="kv" key={item.label}>
                    <span>{item.label}</span>
                    <b>
                      <Badge value={item.value} />
                    </b>
                  </div>
                ))}

                {(drawer.rowMode === 'audit' || (drawer.auditTrail && drawer.auditTrail.length > 0)) && (
                  <div className="df">
                    {drawer.auditTrail && drawer.auditTrail.length > 0 ? (
                      drawer.auditTrail.map((entry, idx) => (
                        <div key={`${entry.action}-${idx}`} style={{ marginBottom: 6 }}>
                          {`// ${entry.time} · ${entry.actor} · ${entry.action}\n`}
                          {entry.old && (
                            <span className="m">{`- ${JSON.stringify(entry.old)}\n`}</span>
                          )}
                          {entry.new && (
                            <span className="p">{`+ ${JSON.stringify(entry.new)}\n`}</span>
                          )}
                        </div>
                      ))
                    ) : (
                      <>
                        {'// audit log\n'}
                        {`  "actor": "${drawer.auditActor ?? 'Founder'}"`}
                      </>
                    )}
                  </div>
                )}

                {localComments.length > 0 && (
                  <div style={{ marginTop: 14 }}>
                    <div style={{ fontSize: 12, color: 'var(--mu)', marginBottom: 6 }}>
                      Reviewer comments ({localComments.length})
                    </div>
                    {localComments.map((c, idx) => (
                      <div
                        key={`${c.actor}-${idx}`}
                        style={{
                          background: 'var(--sf2)',
                          borderRadius: 8,
                          padding: '8px 10px',
                          marginBottom: 6,
                          fontSize: 12.5,
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--mu)', fontSize: 11 }}>
                          <b>{c.actor}</b>
                          <span>{c.time}</span>
                        </div>
                        <div style={{ marginTop: 4 }}>{c.comment}</div>
                      </div>
                    ))}
                  </div>
                )}

                {commentOpen && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <label>
                      Add comment
                      <textarea
                        rows={2}
                        placeholder="Add review note or audit remark..."
                        value={commentText}
                        onChange={(e) => setCommentText(e.target.value)}
                      />
                    </label>
                    <div className="row" style={{ marginTop: 8 }}>
                      <button
                        type="button"
                        className="pb"
                        onClick={async () => {
                          const trimmed = commentText.trim();
                          if (!trimmed) return;
                          if (drawer.projectKind === 'task' && drawer.taskCode && onAddTaskComment) {
                            await onAddTaskComment(drawer.taskCode, trimmed);
                          } else if (drawer.entityId && onAddComment) {
                            await onAddComment(drawer.entityId, trimmed);
                          } else {
                            onToast('Comment noted');
                          }
                          setLocalComments((prev) => [
                            { actor: 'You', comment: trimmed, time: 'Just now' },
                            ...prev,
                          ]);
                          setCommentText('');
                          setCommentOpen(false);
                        }}
                      >
                        Post comment
                      </button>
                      <button
                        type="button"
                        className="sec"
                        onClick={() => setCommentOpen(false)}
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                )}

                {escalateOpen && drawer.canEscalate && onEscalate && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <label>
                      Severity
                      <select
                        value={escalateSeverity}
                        onChange={(e) => setEscalateSeverity(e.target.value as 'Red' | 'Amber')}
                      >
                        <option value="Red">Red · Critical blocker</option>
                        <option value="Amber">Amber · Schedule risk</option>
                      </select>
                    </label>
                    <label>
                      Escalation note for Sprint &amp; Tech Lead
                      <textarea
                        rows={2}
                        placeholder="Describe blocker or action required..."
                        value={escalateNote}
                        onChange={(e) => setEscalateNote(e.target.value)}
                      />
                    </label>
                    <div className="row" style={{ marginTop: 8 }}>
                      <button
                        type="button"
                        className="pb"
                        onClick={async () => {
                          const trimmed = escalateNote.trim() || `Delivery escalation on ${drawer.title}`;
                          await onEscalate({
                            entity_type: drawer.escalationEntityType ?? 'milestone',
                            entity_title: drawer.title,
                            project_name: drawer.escalationProject ?? drawer.title,
                            note: trimmed,
                            severity: escalateSeverity,
                          });
                          setEscalateOpen(false);
                          onClose();
                        }}
                      >
                        Dispatch escalation
                      </button>
                      <button
                        type="button"
                        className="sec"
                        onClick={() => setEscalateOpen(false)}
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                )}

                <div className="row">
                  {drawer.rowMode === 'appr' &&
                  drawer.tableId !== undefined &&
                  drawer.rowIndex !== undefined ? (
                    <>
                      <button
                        type="button"
                        className="pb"
                        onClick={() => {
                          onApproveAction(drawer.tableId!, drawer.rowIndex!, 'Approved');
                          onClose();
                        }}
                      >
                        Approve
                      </button>
                      <button
                        type="button"
                        className="sec"
                        onClick={() => {
                          onApproveAction(drawer.tableId!, drawer.rowIndex!, 'Rejected');
                          onClose();
                        }}
                      >
                        Reject
                      </button>
                    </>
                  ) : (
                    <button
                      type="button"
                      className="pb"
                      onClick={() => {
                        onClose();
                        onToast('Saved');
                      }}
                    >
                      {drawer.type === 'row' ? 'Edit' : 'Save'}
                    </button>
                  )}
                  {drawer.canEscalate && onEscalate && (
                    <button
                      type="button"
                      className="sec"
                      onClick={() => setEscalateOpen((v) => !v)}
                    >
                      Escalate
                    </button>
                  )}
                  {drawer.financeKind === 'invoice' && drawer.entityId && (
                    <>
                      {onRecordPayment && (
                        <button
                          type="button"
                          className="sec"
                          onClick={() => setPayOpen((v) => !v)}
                        >
                          Record Payment
                        </button>
                      )}
                      {onCreditNote && (
                        <button
                          type="button"
                          className="sec"
                          onClick={() => setCnOpen((v) => !v)}
                        >
                          Credit Note
                        </button>
                      )}
                      {onDownloadDocument && (
                        <button
                          type="button"
                          className="sec"
                          onClick={() => onDownloadDocument('invoice', drawer.entityId)}
                        >
                          ⇩ GST Invoice
                        </button>
                      )}
                    </>
                  )}
                  {drawer.financeKind === 'payslip' && drawer.entityId && (
                    <>
                      {onDownloadDocument && (
                        <button
                          type="button"
                          className="sec"
                          onClick={() => onDownloadDocument('payslip', drawer.entityId)}
                        >
                          ⇩ Payslip
                        </button>
                      )}
                      {onRunPayroll && (
                        <button
                          type="button"
                          className="sec"
                          onClick={async () => {
                            await onRunPayroll('Dec 2026');
                            onClose();
                          }}
                        >
                          Run Payroll Batch
                        </button>
                      )}
                    </>
                  )}
                  {drawer.financeKind === 'export' && drawer.exportPackKey && onDownloadDocument && (
                    <button
                      type="button"
                      className="pb"
                      onClick={() => onDownloadDocument(drawer.exportPackKey!)}
                    >
                      ⇩ Download CA Pack
                    </button>
                  )}
                  {drawer.projectKind === 'milestone' && drawer.entityId && onSignoffMilestone && (
                    <button
                      type="button"
                      className="pb"
                      onClick={async () => {
                        await onSignoffMilestone(drawer.entityId!);
                        onClose();
                      }}
                    >
                      Sign Off → Draft Invoice
                    </button>
                  )}
                  {drawer.projectKind === 'cr' && drawer.entityId && onDecideCr && (
                    <>
                      <button
                        type="button"
                        className="pb"
                        onClick={async () => {
                          await onDecideCr(drawer.entityId!, 'Approved');
                          onClose();
                        }}
                      >
                        Approve CR
                      </button>
                      <button
                        type="button"
                        className="sec"
                        onClick={async () => {
                          await onDecideCr(drawer.entityId!, 'Rejected');
                          onClose();
                        }}
                      >
                        Reject CR
                      </button>
                    </>
                  )}
                  {drawer.projectKind === 'bug' && drawer.entityId && onUpdateBugStatus && (
                    <>
                      <button
                        type="button"
                        className="sec"
                        onClick={async () => {
                          await onUpdateBugStatus(drawer.entityId!, 'In Progress');
                          onClose();
                        }}
                      >
                        Start Triage
                      </button>
                      <button
                        type="button"
                        className="pb"
                        onClick={async () => {
                          await onUpdateBugStatus(drawer.entityId!, 'Done');
                          onClose();
                        }}
                      >
                        Mark Resolved
                      </button>
                    </>
                  )}
                  {drawer.projectKind === 'release' && drawer.entityId && onSignoffRelease && (
                    <button
                      type="button"
                      className="pb"
                      onClick={async () => {
                        await onSignoffRelease(drawer.entityId!, relSignoffNotes);
                        onClose();
                      }}
                    >
                      UAT Sign-Off → KB Changelog
                    </button>
                  )}
                  <button
                    type="button"
                    className="sec"
                    onClick={() => setCommentOpen((v) => !v)}
                  >
                    Comment
                  </button>
                </div>

                {drawer.projectKind === 'task' && drawer.taskCode && onSaveTaskPr && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <label>
                      GitHub / GitLab PR Link
                      <div style={{ display: 'flex', gap: 6 }}>
                        <input
                          placeholder="https://github.com/nuvam/repo/pull/42"
                          value={taskPrInput}
                          onChange={(e) => setTaskPrInput(e.target.value)}
                        />
                        <button
                          type="button"
                          className="pb"
                          onClick={async () => {
                            await onSaveTaskPr(drawer.taskCode!, taskPrInput.trim());
                          }}
                        >
                          Save PR
                        </button>
                      </div>
                    </label>
                  </div>
                )}

                {drawer.projectKind === 'release' && drawer.entityId && onSignoffRelease && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <label>
                      Release Changelog Note (synced to KB)
                      <input
                        value={relSignoffNotes}
                        onChange={(e) => setRelSignoffNotes(e.target.value)}
                      />
                    </label>
                  </div>
                )}

                {payOpen && drawer.entityId && onRecordPayment && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <label>
                      Payment amount (₹)
                      <input
                        type="number"
                        placeholder="e.g. 50000"
                        value={payAmount}
                        onChange={(e) => setPayAmount(e.target.value)}
                      />
                    </label>
                    <label>
                      Mode &amp; UTR reference
                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.5fr', gap: 8 }}>
                        <select value={payMode} onChange={(e) => setPayMode(e.target.value as 'UPI' | 'NEFT' | 'RTGS' | 'CHEQUE')}>
                          <option value="NEFT">NEFT</option>
                          <option value="UPI">UPI</option>
                          <option value="RTGS">RTGS</option>
                          <option value="CHEQUE">Cheque</option>
                        </select>
                        <input
                          placeholder="UTR / Txn ID"
                          value={payUtr}
                          onChange={(e) => setPayUtr(e.target.value)}
                        />
                      </div>
                    </label>
                    <div className="row" style={{ marginTop: 8 }}>
                      <button
                        type="button"
                        className="pb"
                        onClick={async () => {
                          const amt = Number(payAmount);
                          if (!amt || amt <= 0) return;
                          await onRecordPayment(drawer.entityId!, {
                            amount: amt,
                            payment_mode: payMode,
                            utr_reference: payUtr.trim() || undefined,
                          });
                          setPayOpen(false);
                          onClose();
                        }}
                      >
                        Post Payment
                      </button>
                    </div>
                  </div>
                )}

                {cnOpen && drawer.entityId && onCreditNote && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <label>
                      Credit note reason
                      <input value={cnReason} onChange={(e) => setCnReason(e.target.value)} />
                    </label>
                    <label>
                      Subtotal excl. GST (₹)
                      <input
                        type="number"
                        placeholder="e.g. 10000"
                        value={cnSubtotal}
                        onChange={(e) => setCnSubtotal(e.target.value)}
                      />
                    </label>
                    <div className="row" style={{ marginTop: 8 }}>
                      <button
                        type="button"
                        className="pb"
                        onClick={async () => {
                          const sub = Number(cnSubtotal);
                          if (!sub || sub <= 0) return;
                          await onCreditNote(drawer.entityId!, { reason: cnReason.trim() || 'Credit note', subtotal: sub });
                          setCnOpen(false);
                          onClose();
                        }}
                      >
                        Issue Credit Note
                      </button>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        </>
      )}
    </aside>
  );
}

export function CommandPalette({
  open,
  commands,
  onClose,
}: {
  open: boolean;
  commands: CommandItem[];
  onClose: () => void;
}) {
  const [query, setQuery] = useState('');
  const [selectedIdx, setSelectedIdx] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setQuery('');
      setSelectedIdx(0);
      setTimeout(() => inputRef.current?.focus(), 10);
    }
  }, [open]);

  if (!open) return null;

  const q = query.toLowerCase();
  const filtered = commands
    .filter((c) => (c.label + ' ' + c.category).toLowerCase().includes(q))
    .slice(0, 9);

  return (
    <div className="pal" role="dialog" aria-label="Command palette">
      <input
        ref={inputRef}
        value={query}
        placeholder="Jump to a module, invoice, project, intern or SOP…"
        onChange={(e) => {
          setQuery(e.target.value);
          setSelectedIdx(0);
        }}
        onKeyDown={(e) => {
          if (e.key === 'ArrowDown') {
            e.preventDefault();
            setSelectedIdx((i) => Math.min(i + 1, Math.max(0, filtered.length - 1)));
          } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            setSelectedIdx((i) => Math.max(0, i - 1));
          } else if (e.key === 'Enter' && filtered[selectedIdx]) {
            e.preventDefault();
            onClose();
            filtered[selectedIdx].action();
          }
        }}
      />
      <ul>
        {filtered.map((cmd, idx) => (
          <li
            key={`${cmd.category}-${cmd.label}`}
            className={idx === selectedIdx ? 'on' : ''}
            onClick={() => {
              onClose();
              cmd.action();
            }}
          >
            {cmd.label}
            <small>{cmd.category}</small>
          </li>
        ))}
        {filtered.length === 0 && (
          <li style={{ color: 'var(--mu)', cursor: 'default' }}>No matching commands</li>
        )}
      </ul>
    </div>
  );
}

