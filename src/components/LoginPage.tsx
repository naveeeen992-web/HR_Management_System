import { useState } from 'react';
import {
  DEMO_USER_CREDENTIALS,
  loginApi,
  registerApi,
  type LoginResponse,
} from '../api/client';
import type { RoleName } from '../types/nuvamos';

const SIGNUP_ROLES: { role: RoleName; label: string }[] = [
  { role: 'Intern', label: 'Intern (Self-Service)' },
  { role: 'Engineer', label: 'Engineer (Projects + Self HRMS)' },
  { role: 'Tech Lead', label: 'Tech Lead / Mentor' },
  { role: 'Operations', label: 'Operations / PM' },
  { role: 'Finance', label: 'Finance & GST' },
  { role: 'Auditor', label: 'External CA / Auditor (Read-Only)' },
];

const CONSTELLATION_NODES = [
  { id: 'people', label: 'HRMS & Attendance', icon: '☺', x: 20, y: 24, desc: 'Biometric & leave sync' },
  { id: 'finance', label: 'Finance & GST', icon: '₹', x: 80, y: 24, desc: 'Invoicing, TDS & payroll' },
  { id: 'projects', label: 'Projects & R&D', icon: '▤', x: 18, y: 74, desc: 'Sprints, SOW & billables' },
  { id: 'talent', label: 'Internships', icon: '✦', x: 82, y: 74, desc: 'Cohorts, reviews & QR certs' },
  { id: 'crm', label: 'CRM & Grants', icon: '◎', x: 50, y: 15, desc: 'Pipeline & compliance' },
] as const;

export function LoginPage({
  onAuthenticated,
  onToggleTheme,
}: {
  onAuthenticated: (auth: LoginResponse) => void;
  onToggleTheme: () => void;
}) {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState(DEMO_USER_CREDENTIALS[0].email);
  const [password, setPassword] = useState(DEMO_USER_CREDENTIALS[0].password);
  const [signupRole, setSignupRole] = useState<RoleName>('Intern');
  const [totpCode, setTotpCode] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeNode, setActiveNode] = useState<string>('people');
  const [mousePos, setMousePos] = useState({ x: '50%', y: '45%' });
  const [cardPos, setCardPos] = useState({ x: '50%', y: '20%' });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (mode === 'login') {
        const res = await loginApi(email, password, totpCode || undefined);
        onAuthenticated(res);
      } else {
        const res = await registerApi(fullName, email, password, signupRole);
        onAuthenticated(res);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  const currentNode =
    CONSTELLATION_NODES.find((n) => n.id === activeNode) ?? CONSTELLATION_NODES[0];

  return (
    <div
      className="lg-wrap"
      style={{ '--mx': mousePos.x, '--my': mousePos.y } as React.CSSProperties}
      onMouseMove={(e) => setMousePos({ x: `${e.clientX}px`, y: `${e.clientY}px` })}
    >
      <div className="lg-bg-dots" />
      <div className="lg-bg-glow" />

      <button
        type="button"
        className="ib lg-theme"
        onClick={onToggleTheme}
        aria-label="Toggle theme"
        title="Toggle light/dark mode"
      >
        ◐
      </button>

      <div className="lg-shell">
        <aside className="lg-showcase">
          <div className="lg-brand">
            <div className="lg">P</div>
            <span>PeopleSync</span>
          </div>

          <h1>Unify people, finance, and delivery in one workspace.</h1>

          <div className="lg-constellation">
            <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
              {CONSTELLATION_NODES.map((node) => (
                <line
                  key={node.id}
                  x1="50"
                  y1="50"
                  x2={node.x}
                  y2={node.y}
                  className={`lg-link${activeNode === node.id ? ' active' : ''}`}
                />
              ))}
            </svg>

            <div className="lg-hub">PS</div>

            {CONSTELLATION_NODES.map((node) => (
              <button
                key={node.id}
                type="button"
                className={`lg-node${activeNode === node.id ? ' on' : ''}`}
                style={{ left: `${node.x}%`, top: `${node.y}%` }}
                onMouseEnter={() => setActiveNode(node.id)}
                onFocus={() => setActiveNode(node.id)}
              >
                <i>{node.icon}</i>
                <span>{node.label}</span>
              </button>
            ))}

            <div className="lg-hub-status">
              <b>{currentNode.label}</b>
              <span>{currentNode.desc}</span>
            </div>
          </div>

          <div className="lg-pillars">
            <span className="lg-pillar-pill">Command &amp; Growth</span>
            <span className="lg-pillar-pill">People &amp; Talent</span>
            <span className="lg-pillar-pill">Finance &amp; Governance</span>
            <span className="lg-pillar-pill">Platform &amp; Ops</span>
          </div>
        </aside>

        <section
          className="lg-card"
          style={{ '--cx': cardPos.x, '--cy': cardPos.y } as React.CSSProperties}
          onMouseMove={(e) => {
            const rect = e.currentTarget.getBoundingClientRect();
            setCardPos({
              x: `${e.clientX - rect.left}px`,
              y: `${e.clientY - rect.top}px`,
            });
          }}
        >
          <div className="lg-tabs">
            <button
              type="button"
              className={mode === 'login' ? 'on' : ''}
              onClick={() => {
                setMode('login');
                setError(null);
              }}
            >
              Sign In
            </button>
            <button
              type="button"
              className={mode === 'register' ? 'on' : ''}
              onClick={() => {
                setMode('register');
                setError(null);
                setEmail('');
                setPassword('');
              }}
            >
              Create Account
            </button>
          </div>

          <h2>{mode === 'login' ? 'Sign in to PeopleSync' : 'Create your account'}</h2>
          <p className="lg-sub">
            {mode === 'login'
              ? 'Enter your credentials to access your workspace.'
              : 'Register a new user account with role-based permissions.'}
          </p>

          {error && <div className="lg-err">{error}</div>}

          <form onSubmit={handleSubmit}>
            {mode === 'register' && (
              <label className="lg-field">
                Full name
                <input
                  type="text"
                  required
                  placeholder="e.g., Priya Nair"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </label>
            )}

            <label className="lg-field">
              Work email
              <input
                type="email"
                required
                placeholder="name@company.in"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </label>

            <label className="lg-field">
              Password
              <div className="lg-pw-wrap">
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  minLength={mode === 'register' ? 8 : 1}
                  placeholder="Enter your password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
                <button
                  type="button"
                  className="lg-pw-btn"
                  onClick={() => setShowPassword((v) => !v)}
                >
                  {showPassword ? 'Hide' : 'Show'}
                </button>
              </div>
            </label>

            {mode === 'register' ? (
              <label className="lg-field">
                Role
                <select
                  value={signupRole}
                  onChange={(e) => setSignupRole(e.target.value as RoleName)}
                >
                  {SIGNUP_ROLES.map((item) => (
                    <option key={item.role} value={item.role}>
                      {item.label}
                    </option>
                  ))}
                </select>
              </label>
            ) : (
              <label className="lg-field">
                2FA Code (optional)
                <input
                  type="text"
                  inputMode="numeric"
                  placeholder="6-digit code"
                  value={totpCode}
                  onChange={(e) => setTotpCode(e.target.value)}
                />
              </label>
            )}

            <button type="submit" className="pb lg-submit" disabled={loading}>
              {loading
                ? 'Signing in…'
                : mode === 'login'
                  ? 'Sign in →'
                  : 'Create account →'}
            </button>
          </form>

          {mode === 'login' && (
            <div className="lg-roles">
              <div className="lg-roles-head">
                <span>Role accounts · click to fill</span>
                <span>8 roles</span>
              </div>
              <div className="lg-role-grid">
                {DEMO_USER_CREDENTIALS.map((cred) => (
                  <button
                    key={cred.email}
                    type="button"
                    className={`lg-role-btn${
                      email.trim().toLowerCase() === cred.email ? ' on' : ''
                    }`}
                    onClick={() => {
                      setEmail(cred.email);
                      setPassword(cred.password);
                      setError(null);
                    }}
                  >
                    <i className="av">{cred.role[0]}</i>
                    <div>
                      <b>{cred.role}</b>
                      <small>{cred.email}</small>
                    </div>
                    <span className="lg-role-arrow">→</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
