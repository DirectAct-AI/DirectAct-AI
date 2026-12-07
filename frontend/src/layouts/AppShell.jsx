import { useEffect, useMemo } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { AnimatePresence, motion } from 'motion/react';
import {
  MessageSquareText, History, FileText, Globe2, Settings, Plus, Hand, ChevronRight, Trash2,
} from 'lucide-react';
import { Logo, LogoMark } from '../components/brand/Logo.jsx';
import { IconButton } from '../components/ui/Button.jsx';
import { confirmAction } from '../components/ui/Confirm.jsx';
import { toast } from '../components/ui/Toast.jsx';
import { useApp } from '../store/app.js';
import { useAuth } from '../store/auth.js';
import { useBrowser } from '../store/browser.js';
import { sessionsApi, errorMessage } from '../lib/api.js';
import { useSessionSocket } from '../lib/socket.js';
import { loadVoicePrefs } from '../lib/speech.js';
import { cx, initials, relativeTime } from '../lib/format.js';

export const NAV = [
  { to: '/app', label: 'Workspace', icon: MessageSquareText, end: false, match: (p) => p === '/app' || p.startsWith('/app/c/') },
  { to: '/app/history', label: 'History', icon: History },
  { to: '/app/documents', label: 'Documents', icon: FileText },
  { to: '/app/browser', label: 'Browser', icon: Globe2 },
  { to: '/app/settings', label: 'Settings', icon: Settings },
];

function isActive(item, pathname) {
  return item.match ? item.match(pathname) : pathname.startsWith(item.to);
}

export default function AppShell() {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const activeSessionId = useApp((s) => s.activeSessionId);
  const setSessions = useApp((s) => s.setSessions);
  const interventions = useApp((s) => s.interventions);
  const refreshBrowser = useBrowser((s) => s.refresh);

  useSessionSocket(activeSessionId);

  useEffect(() => {
    sessionsApi.list().then(setSessions).catch((e) => { setSessions([]); toast(errorMessage(e), 'bad'); });
    loadVoicePrefs();
  }, [setSessions]);

  useEffect(() => {
    refreshBrowser();
    const id = setInterval(refreshBrowser, 20000);
    const onFocus = () => refreshBrowser();
    window.addEventListener('focus', onFocus);
    return () => { clearInterval(id); window.removeEventListener('focus', onFocus); };
  }, [refreshBrowser]);

  const pending = useMemo(() => Object.values(interventions).filter((i) => i.session_id === activeSessionId), [interventions, activeSessionId]);
  const onWorkspace = NAV[0].match(pathname);

  return (
    <div className="flex min-h-dvh bg-bg">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-[100] focus:rounded-ctl focus:bg-ember focus:px-3 focus:py-2 focus:text-on-ember">Skip to content</a>
      <SideNav pathname={pathname} />
      <div className="flex min-w-0 flex-1 flex-col">
        <MobileTopBar />
        <AnimatePresence>
          {pending.length > 0 && !onWorkspace && (
            <motion.button
              initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}
              onClick={() => navigate(activeSessionId ? `/app/c/${activeSessionId}` : '/app')}
              className="mx-3 mt-3 flex items-center gap-3 rounded-[14px] border border-amber/40 bg-amber-soft px-4 py-3 text-left md:mx-6"
            >
              <Hand size={18} className="shrink-0 text-amber" />
              <span className="min-w-0 flex-1 text-sm"><strong className="font-semibold">Direct Act needs you:</strong> {pending[0].title}</span>
              <ChevronRight size={18} className="text-amber" />
            </motion.button>
          )}
        </AnimatePresence>
        <main id="main" className={cx('flex min-h-0 flex-1 flex-col md:pb-0', !onWorkspace && 'pb-[calc(4.25rem+env(safe-area-inset-bottom))]')}>
          <Outlet />
        </main>
      </div>
      <BottomTabs pathname={pathname} pendingCount={pending.length} />
    </div>
  );
}

function SideNav({ pathname }) {
  const navigate = useNavigate();
  const user = useAuth((s) => s.user);
  const sessions = useApp((s) => s.sessions);
  const activeSessionId = useApp((s) => s.activeSessionId);
  const setActiveSession = useApp((s) => s.setActiveSession);
  const removeSession = useApp((s) => s.removeSession);
  const status = useBrowser((s) => s.status);
  const profiles = useBrowser((s) => s.profiles);
  const active = profiles.find((p) => p.active);

  const newTask = () => { setActiveSession(null); navigate('/app'); };
  const del = async (s) => {
    const ok = await confirmAction({ title: 'Delete this conversation?', body: `“${s.name}” and its messages will be removed. Task history stays in History until you delete it there.`, confirmLabel: 'Delete', danger: true });
    if (!ok) return;
    try { await sessionsApi.remove(s.id); removeSession(s.id); if (activeSessionId === s.id) navigate('/app'); }
    catch (e) { toast(errorMessage(e), 'bad'); }
  };

  return (
    <aside className="sticky top-0 hidden h-dvh w-[76px] shrink-0 flex-col overflow-y-auto border-r border-line bg-surface md:flex lg:w-[264px]" aria-label="Primary">
      <div className="flex h-16 items-center px-5 lg:px-5">
        <NavLink to="/app" aria-label="Direct Act workspace" className="hidden lg:block"><Logo size={28} /></NavLink>
        <NavLink to="/app" aria-label="Direct Act workspace" className="mx-auto lg:hidden"><LogoMark size={30} /></NavLink>
      </div>
      <div className="px-3">
        <button onClick={newTask}
          className="flex h-11 w-full items-center justify-center gap-2 rounded-ctl bg-ember font-semibold text-on-ember shadow-[0_8px_22px_-12px_var(--ember)] transition-transform active:scale-[0.98] lg:justify-start lg:px-4"
          title="New task">
          <Plus size={18} strokeWidth={2.5} /><span className="hidden lg:inline">New task</span>
        </button>
      </div>
      <nav className="mt-4 space-y-1 px-3">
        {NAV.map((item) => {
          const on = isActive(item, pathname);
          const Icon = item.icon;
          return (
            <NavLink key={item.to} to={item.to} title={item.label} aria-current={on ? 'page' : undefined}
              className={cx('relative flex h-11 items-center justify-center gap-3 rounded-ctl text-[14.5px] font-medium transition-colors lg:justify-start lg:px-3.5',
                on ? 'bg-raised text-text' : 'text-muted hover:bg-raised/60 hover:text-text')}>
              {on && <span className="absolute left-0 top-2.5 h-6 w-[3px] rounded-r bg-ember" aria-hidden="true" />}
              <Icon size={19} className={on ? 'text-ember' : ''} />
              <span className="hidden lg:inline">{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      <div className="mt-6 hidden min-h-0 flex-1 flex-col px-3 lg:flex">
        <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-[0.08em] text-faint">Recent conversations</p>
        <div className="-mx-1 min-h-0 flex-1 space-y-0.5 overflow-y-auto px-1 pb-3">
          {sessions.length === 0 && <p className="px-3 text-sm text-faint">Your conversations appear here.</p>}
          {sessions.map((s) => {
            const on = s.id === activeSessionId && NAV[0].match(pathname);
            return (
              <div key={s.id} className={cx('group flex items-center rounded-ctl', on ? 'bg-raised' : 'hover:bg-raised/60')}>
                <NavLink to={`/app/c/${s.id}`} className="min-w-0 flex-1 px-3 py-2">
                  <span className={cx('block truncate text-sm', on ? 'text-text' : 'text-muted group-hover:text-text')}>{s.name}</span>
                  <span className="block text-[11px] text-faint">{relativeTime(s.updated_at)}</span>
                </NavLink>
                <IconButton label={`Delete conversation ${s.name}`} size="sm" className="opacity-0 focus:opacity-100 group-hover:opacity-100" onClick={() => del(s)}>
                  <Trash2 size={15} />
                </IconButton>
              </div>
            );
          })}
        </div>
      </div>
      <div className="flex-1 lg:hidden" />

      <div className="space-y-1 border-t border-line p-3">
        <NavLink to="/app/browser" title="Chrome status"
          className="flex items-center justify-center gap-2.5 rounded-ctl px-2 py-2 text-sm hover:bg-raised lg:justify-start lg:px-3">
          <span className={cx('size-2.5 shrink-0 rounded-full', status?.connected ? 'bg-signal' : active ? 'bg-amber' : 'bg-faint')} />
          <span className="hidden min-w-0 lg:block">
            <span className="block truncate text-[13px] font-medium">{active?.display_name ?? 'No Chrome profile'}</span>
            <span className="block text-[11px] text-faint">{status?.connected ? `Connected · ${status.tabs} tab${status.tabs === 1 ? '' : 's'}` : active ? 'Not connected' : 'Choose a profile'}</span>
          </span>
        </NavLink>
        <NavLink to="/app/settings" title="Account settings" className="flex items-center justify-center gap-2.5 rounded-ctl px-2 py-2 hover:bg-raised lg:justify-start lg:px-3">
          <span className="grid size-8 shrink-0 place-items-center rounded-full bg-ember-soft font-display text-xs font-semibold text-ember">{initials(user?.name)}</span>
          <span className="hidden min-w-0 lg:block">
            <span className="block truncate text-[13px] font-medium">{user?.name}</span>
            <span className="block truncate text-[11px] text-faint">{user?.email}</span>
          </span>
        </NavLink>
      </div>
    </aside>
  );
}

function MobileTopBar() {
  const navigate = useNavigate();
  const setActiveSession = useApp((s) => s.setActiveSession);
  const status = useBrowser((s) => s.status);
  const active = useBrowser((s) => s.profiles.find((p) => p.active));
  return (
    <header className="sticky top-0 z-30 flex h-14 items-center gap-2 border-b border-line bg-bg/90 px-3 backdrop-blur-md safe-top md:hidden">
      <NavLink to="/app" aria-label="Direct Act workspace"><Logo size={26} /></NavLink>
      <div className="flex-1" />
      <NavLink to="/app/browser" className="flex h-9 items-center gap-2 rounded-full border border-line px-3 text-xs text-muted" aria-label="Chrome status">
        <span className={cx('size-2 rounded-full', status?.connected ? 'bg-signal' : active ? 'bg-amber' : 'bg-faint')} />
        {status?.connected ? 'Chrome' : active ? 'Not connected' : 'No profile'}
      </NavLink>
      <IconButton label="New task" onClick={() => { setActiveSession(null); navigate('/app'); }} className="text-ember">
        <Plus size={22} />
      </IconButton>
    </header>
  );
}

function BottomTabs({ pathname, pendingCount }) {
  return (
    <nav className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-surface/95 backdrop-blur-md safe-bottom md:hidden" aria-label="Primary">
      <div className="grid h-[4.25rem] grid-cols-5">
        {NAV.map((item) => {
          const on = isActive(item, pathname);
          const Icon = item.icon;
          return (
            <NavLink key={item.to} to={item.to} aria-current={on ? 'page' : undefined}
              className={cx('relative flex flex-col items-center justify-center gap-1 text-[11px] font-medium', on ? 'text-ember' : 'text-muted')}>
              {on && <span className="absolute top-0 h-[3px] w-8 rounded-b bg-ember" aria-hidden="true" />}
              <span className="relative">
                <Icon size={21} />
                {item.to === '/app' && pendingCount > 0 && <span className="absolute -right-1.5 -top-1 size-2.5 rounded-full border-2 border-surface bg-amber" />}
              </span>
              {item.label}
            </NavLink>
          );
        })}
      </div>
    </nav>
  );
}
