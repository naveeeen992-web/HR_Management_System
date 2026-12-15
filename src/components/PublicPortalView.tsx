import { useEffect, useState } from 'react';
import {
  downloadPublicPortalInvoicePdfApi,
  fetchPublicPortalApi,
  signoffPublicPortalUatApi,
} from '../api/client';
import type { PublicPortalData } from '../types/nuvamos';
import { Badge } from './Badge';

export function PublicPortalView({
  token,
  onBackToApp,
}: {
  token: string;
  onBackToApp: () => void;
}) {
  const [data, setData] = useState<PublicPortalData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [acceptedBy, setAcceptedBy] = useState('');
  const [buildVersion, setBuildVersion] = useState('3.2');
  const [remarks, setRemarks] = useState('');
  const [selectedMsId, setSelectedMsId] = useState('');
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const loadPortal = async (t: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchPublicPortalApi<PublicPortalData>(t);
      setData(res);
      if (res.milestones[0]?.id) {
        setSelectedMsId(res.milestones[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invalid or expired portal link');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPortal(token);
  }, [token]);

  return (
    <div
      style={{
        minHeight: '100vh',
        background: 'var(--bg)',
        padding: '32px 20px',
        display: 'grid',
        placeItems: 'start center',
      }}
    >
      <div style={{ width: 'min(920px, 100%)', display: 'grid', gap: 16 }}>
        <section className="c" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
          <div>
            <small style={{ color: 'var(--ac)', fontWeight: 700, letterSpacing: '0.06em' }}>
              PEOPLESYNC · READ-ONLY EXTERNAL CLIENT PORTAL
            </small>
            <h2 style={{ margin: '4px 0 0', fontSize: 22 }}>
              {data ? `${data.client} Workspace` : 'Client Delivery Portal'}
            </h2>
            {data && (
              <small style={{ color: 'var(--mu)' }}>GSTIN: {data.gstin}</small>
            )}
          </div>
          <button type="button" className="sec" onClick={onBackToApp}>
            Team Sign in →
          </button>
        </section>

        {loading && (
          <section className="c" style={{ color: 'var(--mu)' }}>
            Validating signed magic-link session…
          </section>
        )}

        {!loading && error && (
          <section className="al">✕ {error}</section>
        )}

        {statusMsg && (
          <section className="c" style={{ background: 'var(--sf2)', fontWeight: 600 }}>
            ✓ {statusMsg}
          </section>
        )}

        {!loading && data && (
          <>
            <section className="c">
              <h3>Milestone Delivery Stepper</h3>
              {data.milestones.length === 0 ? (
                <div style={{ color: 'var(--mu)', fontSize: 13 }}>No active deliverables scheduled yet.</div>
              ) : (
                data.milestones.map((m) => {
                  const pct = m.status === 'Signed Off' ? 100 : m.status === 'In Progress' ? 70 : 20;
                  return (
                    <div className="pr" key={m.id}>
                      <div>
                        <span>
                          {m.title} <small style={{ color: 'var(--mu)' }}>(Due {m.due_date})</small>
                        </span>
                        <em>
                          <Badge value={m.status} />
                        </em>
                      </div>
                      <div className="tr">
                        <i style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  );
                })
              )}
            </section>

            <div className="split">
              <section className="c">
                <h3>Invoices &amp; Tax Documents</h3>
                {data.invoices.length === 0 ? (
                  <div style={{ color: 'var(--mu)', fontSize: 13 }}>No invoices issued yet.</div>
                ) : (
                  <div style={{ display: 'grid', gap: 8 }}>
                    {data.invoices.map((inv) => (
                      <div key={inv.id} className="kv" style={{ alignItems: 'center' }}>
                        <div>
                          <b>{inv.invoice_number}</b>
                          <div>
                            <small style={{ color: 'var(--mu)' }}>
                              ₹{Number(inv.total_amount).toLocaleString('en-IN')} · Due {inv.due_date}
                            </small>
                          </div>
                        </div>
                        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                          <Badge value={inv.status} />
                          <button
                            type="button"
                            className="sec"
                            style={{ fontSize: 12, padding: '4px 10px' }}
                            onClick={async () => {
                              try {
                                const blob = await downloadPublicPortalInvoicePdfApi(token, inv.id);
                                const url = URL.createObjectURL(blob);
                                const a = document.createElement('a');
                                a.href = url;
                                a.download = `${inv.invoice_number}.pdf`;
                                a.click();
                                URL.revokeObjectURL(url);
                              } catch (err) {
                                setStatusMsg(err instanceof Error ? err.message : 'PDF download failed');
                              }
                            }}
                          >
                            ⇩ PDF
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <section className="c">
                <h3>UAT Acceptance Sign-Off</h3>
                <form
                  className="fm"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    if (!acceptedBy.trim()) return;
                    try {
                      const res = await signoffPublicPortalUatApi(token, {
                        build_version: buildVersion.trim() || '3.2',
                        accepted_by: acceptedBy.trim(),
                        milestone_id: selectedMsId || undefined,
                        remarks: remarks.trim(),
                      });
                      setStatusMsg(
                        `UAT build ${res.build_version} signed off by ${acceptedBy.trim()} · Synced to Projects & Finance.`,
                      );
                      setRemarks('');
                      await loadPortal(token);
                    } catch (err) {
                      setStatusMsg(err instanceof Error ? err.message : 'UAT sign-off failed');
                    }
                  }}
                >
                  <label>
                    Your Full Name
                    <input
                      required
                      placeholder="Stakeholder full name"
                      value={acceptedBy}
                      onChange={(e) => setAcceptedBy(e.target.value)}
                    />
                  </label>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                    <label>
                      Staging Build Version
                      <input value={buildVersion} onChange={(e) => setBuildVersion(e.target.value)} />
                    </label>
                    <label>
                      Milestone (Optional)
                      <select value={selectedMsId} onChange={(e) => setSelectedMsId(e.target.value)}>
                        <option value="">General Build Sign-Off</option>
                        {data.milestones.map((m) => (
                          <option key={m.id} value={m.id}>
                            {m.title}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>
                  <label>
                    Acceptance Remarks
                    <textarea
                      rows={2}
                      placeholder="Confirm staging test criteria verified..."
                      value={remarks}
                      onChange={(e) => setRemarks(e.target.value)}
                    />
                  </label>
                  <button type="submit" className="pb" style={{ marginTop: 6 }}>
                    Approve &amp; Sign Off UAT
                  </button>
                </form>
              </section>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
