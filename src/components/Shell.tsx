import type { ApiUser } from '../api/client';
import { MODULES, QUICK_CREATE_ITEMS } from '../data/modules';
import { getAccessLevel, PILLARS, ROLE_LABELS } from '../data/rbac';
import type {
  AccessLevel,
  ModuleDef,
  ModuleId,
  NotificationItem,
  RoleName,
} from '../types/nuvamos';

export type PopoverId = 'qc' | 'nt' | 'pf' | null;

export function Sidebar({
  role,
  activeModuleId,
  rbacMatrix,
  onNavigate,
  onToggleCollapse,
}: {
  role: RoleName;
  activeModuleId: ModuleId;
  rbacMatrix: Record<RoleName, AccessLevel[]>;
  onNavigate: (moduleId: ModuleId) => void;
  onToggleCollapse: () => void;
}) {
  return (
    <aside className="sb">
      <div className="bn">
        <div className="lg">P</div>
        <span>PeopleSync</span>
      </div>
      <nav className="nv">
        {PILLARS.map((pillarName, pIdx) => {
          const items = MODULES.filter(
            (m) =>
              m.pillar === pIdx &&
              (m.id === 1 || getAccessLevel(rbacMatrix, role, m.id) !== 'N'),
          );
          if (items.length === 0) return null;
          return (
            <div key={pillarName}>
              <div className="pl">{pillarName}</div>
              {items.map((mod) => {
                const lvl = getAccessLevel(rbacMatrix, role, mod.id);
                const label =
                  mod.id === 1 && role !== 'Founder' && role !== 'Admin'
                    ? 'My Workspace'
                    : mod.name;
                return (
                  <button
                    key={mod.id}
                    type="button"
                    className={`ni${mod.id === activeModuleId ? ' on' : ''}`}
                    onClick={() => onNavigate(mod.id)}
                  >
                    <span className="i">{mod.icon}</span>
                    <span className="t">{label}</span>
                    {mod.id !== 1 && (lvl === 'R' || lvl === 'S') && (
                      <span className="tg">{lvl === 'R' ? 'READ' : 'SELF'}</span>
                    )}
                  </button>
                );
              })}
            </div>
          );
        })}
      </nav>
      <div className="sf">
        <button type="button" className="ni" onClick={onToggleCollapse}>
          <span className="i">⇤</span>
          <span className="t">Collapse sidebar</span>
        </button>
      </div>
    </aside>
  );
}

export function TopHeader({
  user,
  moduleDef,
  tabTitle,
  activePopover,
  notifications,
  apiConnected,
  onToggleBurger,
  onOpenPalette,
  onTogglePopover,
  onToggleTheme,
  onSyncBackend,
  onOpenTwoFactor,
  onLogout,
  onOpenForm,
  onNotificationClick,
}: {
  user: ApiUser;
  moduleDef: ModuleDef;
  tabTitle: string;
  activePopover: PopoverId;
  notifications: NotificationItem[];
  apiConnected: boolean;
  onToggleBurger: () => void;
  onOpenPalette: () => void;
  onTogglePopover: (id: Exclude<PopoverId, null>) => void;
  onToggleTheme: () => void;
  onSyncBackend: () => void;
  onOpenTwoFactor?: () => void;
  onLogout: () => void;
  onOpenForm: (formTitle: string) => void;
  onNotificationClick: (n: NotificationItem) => void;
}) {
  const role = user.role_name;
  const title =
    moduleDef.id === 1
      ? role === 'Founder' || role === 'Admin'
        ? 'Command Center'
        : `${ROLE_LABELS[role] ?? role} workspace`
      : moduleDef.name;
  const unreadCount = notifications.filter((n) => !n.read).length;
  const initials = user.full_name
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  return (
    <header className="hd">
      <button type="button" className="ib" onClick={onToggleBurger} aria-label="Menu">
        ☰
      </button>
      <div className="bc">
        PeopleSync / {PILLARS[moduleDef.pillar]} / <b>{title}</b> / {tabTitle}
      </div>
      <button type="button" className="sr" onClick={onOpenPalette}>
        <span>⌕</span>
        <span>Search invoices, projects, interns, SOPs…</span>
        <kbd>⌘K</kbd>
      </button>
      <button type="button" className="pb" onClick={() => onTogglePopover('qc')}>
        ＋ <span className="t">Create</span>
      </button>
      <button type="button" className="ib" onClick={onToggleTheme} aria-label="Theme">
        ◐
      </button>
      <button
        type="button"
        className="ib"
        onClick={() => onTogglePopover('nt')}
        aria-label="Notifications"
      >
        🔔
        {unreadCount > 0 && <span className="nb">{unreadCount}</span>}
      </button>
      <button
        type="button"
        className="pf"
        onClick={() => onTogglePopover('pf')}
        title={`${user.full_name} (${ROLE_LABELS[role]})`}
      >
        <i className="av">{initials}</i>
        <span className="t">{user.full_name}</span>
        <span className="dot" style={{ background: apiConnected ? 'var(--ok)' : 'var(--wn)' }} />
      </button>

      {activePopover === 'qc' && (
        <div className="pop">
          <h4>Quick create</h4>
          {QUICK_CREATE_ITEMS.map((item) => (
            <button key={item} type="button" onClick={() => onOpenForm(item)}>
              <span>＋</span>
              {item}
            </button>
          ))}
        </div>
      )}

      {activePopover === 'nt' && (
        <div className="pop" style={{ width: 340 }}>
          <h4>Notifications</h4>
          {notifications.map((n) => (
            <button key={n.id} type="button" onClick={() => onNotificationClick(n)}>
              <span
                className="dot"
                style={{ background: n.read ? 'var(--mu)' : 'var(--wn)' }}
              />
              <span>
                {n.title}
                <br />
                <small style={{ color: 'var(--mu)' }}>{n.category}</small>
              </span>
            </button>
          ))}
        </div>
      )}

      {activePopover === 'pf' && (
        <div className="pop">
          <h4>Authenticated Session</h4>
          <div style={{ padding: '6px 10px 10px', borderBottom: '1px solid var(--ln)' }}>
            <b style={{ display: 'block' }}>{user.full_name}</b>
            <small style={{ color: 'var(--mu)', display: 'block' }}>{user.email}</small>
            <span className="bg ok" style={{ marginTop: 6 }}>
              {ROLE_LABELS[role] ?? role}
            </span>
          </div>
          <h4>Account · {apiConnected ? 'PostgreSQL Live' : 'Local'}</h4>
          <button type="button" onClick={onSyncBackend}>
            ⟳ Sync live database
          </button>
          <button
            type="button"
            onClick={() => {
              if (onOpenTwoFactor) onOpenTwoFactor();
            }}
          >
            🔐 TOTP 2FA · {user.mfa_enabled ? 'enforced' : 'setup'}
          </button>
          <button type="button" onClick={onToggleTheme}>
            ◐ Toggle dark mode
          </button>
          <button type="button" style={{ color: 'var(--bd)', fontWeight: 600 }} onClick={onLogout}>
            ⎋ Sign out / Switch user
          </button>
        </div>
      )}
    </header>
  );
}

export function MobileBottomNav({
  role,
  activeModuleId,
  rbacMatrix,
  onNavigate,
  onToggleBurger,
}: {
  role: RoleName;
  activeModuleId: ModuleId;
  rbacMatrix: Record<RoleName, AccessLevel[]>;
  onNavigate: (moduleId: ModuleId) => void;
  onToggleBurger: () => void;
}) {
  const quickIds: ModuleId[] = [1, 3, 2, 10];
  return (
    <nav className="bt">
      {quickIds
        .filter((id) => id === 1 || getAccessLevel(rbacMatrix, role, id) !== 'N')
        .map((id) => {
          const mod = MODULES.find((m) => m.id === id)!;
          return (
            <button
              key={id}
              type="button"
              className={id === activeModuleId ? 'on' : ''}
              onClick={() => onNavigate(id)}
            >
              <i>{mod.icon}</i>
              {id === 1 ? 'Home' : mod.name.split(' ')[0]}
            </button>
          );
        })}
      <button type="button" onClick={onToggleBurger}>
        <i>☰</i>More
      </button>
    </nav>
  );
}
