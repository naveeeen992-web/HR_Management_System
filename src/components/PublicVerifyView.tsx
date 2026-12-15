import { useEffect, useState } from 'react';
import { verifyCertificatePublicApi, type PublicVerifyResult } from '../api/client';
import { Badge } from './Badge';

export function PublicVerifyView({
  certCode,
  onBackToPortal,
}: {
  certCode: string;
  onBackToPortal: () => void;
}) {
  const [queryCode, setQueryCode] = useState(certCode);
  const [result, setResult] = useState<PublicVerifyResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const runLookup = async (code: string) => {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const data = await verifyCertificatePublicApi(code.trim());
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verification failed');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setQueryCode(certCode);
    runLookup(certCode);
  }, [certCode]);

  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'grid',
        placeItems: 'center',
        padding: 24,
        background: 'var(--bg)',
      }}
    >
      <section className="c" style={{ width: 'min(540px, 100%)', padding: 28 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
          <div>
            <small style={{ color: 'var(--ac)', fontWeight: 700, letterSpacing: '0.06em' }}>
              PEOPLESYNC · PUBLIC CREDENTIAL REGISTRY
            </small>
            <h2 style={{ margin: '4px 0 0', fontSize: 20 }}>Certificate Verification</h2>
          </div>
          <button type="button" className="sec" onClick={onBackToPortal}>
            Sign in →
          </button>
        </div>

        <form
          style={{ display: 'flex', gap: 8, marginBottom: 18 }}
          onSubmit={(e) => {
            e.preventDefault();
            if (queryCode.trim()) runLookup(queryCode.trim());
          }}
        >
          <input
            value={queryCode}
            placeholder="e.g. NV-CRT-2026-0098"
            onChange={(e) => setQueryCode(e.target.value)}
            style={{ flex: 1 }}
          />
          <button type="submit" className="pb">
            Verify ID
          </button>
        </form>

        {loading && <div style={{ color: 'var(--mu)', fontSize: 13 }}>Verifying cryptographic registry…</div>}

        {!loading && error && (
          <div className="al" style={{ marginTop: 8 }}>
            ✕ {error}
          </div>
        )}

        {!loading && result && (
          <div style={{ display: 'grid', gap: 8 }}>
            <div style={{ padding: '10px 12px', borderRadius: 10, background: 'var(--sf2)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <b>Authentic Credential Verified</b>
              <Badge value={result.status} />
            </div>
            <div className="kv">
              <span>Certificate ID</span>
              <b>{result.cert_id}</b>
            </div>
            <div className="kv">
              <span>Recipient</span>
              <b>{result.intern_name}</b>
            </div>
            <div className="kv">
              <span>Engineering Track</span>
              <b>{result.track}</b>
            </div>
            <div className="kv">
              <span>Credential Type</span>
              <b>{result.cert_type}</b>
            </div>
            <div className="kv">
              <span>Issuing Organization</span>
              <b>{result.issuer}</b>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
