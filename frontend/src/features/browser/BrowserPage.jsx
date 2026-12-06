import { useEffect } from 'react';
import { CheckCircle2, AppWindow, Globe2, Link2, Power, RefreshCw, ShieldCheck, XCircle } from 'lucide-react';
import { PageHeader } from '../../components/ui/PageHeader.jsx';
import { Button } from '../../components/ui/Button.jsx';
import { Pill } from '../../components/ui/Pill.jsx';
import { Spinner } from '../../components/ui/Spinner.jsx';
import { confirmAction } from '../../components/ui/Confirm.jsx';
import { toast } from '../../components/ui/Toast.jsx';
import { useBrowser } from '../../store/browser.js';
import { browserApi } from '../../lib/api.js';
import { LiveView } from '../workspace/LiveView.jsx';
import { NetworkAccessCard } from './NetworkAccessCard.jsx';
import { cx } from '../../lib/format.js';

const SWATCH = ['#FF5B1F', '#22C7B2', '#F5B53D', '#4F8CFF', '#E4577B', '#8BC34A', '#00A3E0', '#C08A5B'];
const colorFor = (id) => { let h = 0; for (const c of id) h = (h * 31 + c.charCodeAt(0)) >>> 0; return SWATCH[h % SWATCH.length]; };

export default function BrowserPage() {
  const { profiles, status, loaded, error, busy, refresh, run, userDataDir } = useBrowser();
  const active = profiles.find((p) => p.active);
  useEffect(() => { document.title = 'Browser — Direct Act'; refresh(); }, [refresh]);

  const authorize = async (p) => {
    const ok = await confirmAction({
      title: `Use “${p.display_name}” with Direct Act?`, confirmLabel: 'Authorize profile',
      body: 'Direct Act opens its own Chrome window for this profile, in a separate profile folder (Chrome doesn’t allow automating your everyday profile folder directly). Sign in to your sites there once.\n\nDirect Act never reads, exports or stores your cookies or saved passwords, and it never closes Chrome when a task ends.',
    });
    if (ok && await run(() => browserApi.authorize(p.profile_id))) toast(`“${p.display_name}” authorized`);
  };
  const revoke = async (p) => {
    const ok = await confirmAction({ title: `Stop using “${p.display_name}”?`, confirmLabel: 'Revoke', danger: true,
      body: 'Direct Act won’t use this profile for tasks until you authorize it again. Its Chrome window is not closed.' });
    if (ok && await run(() => browserApi.revoke(p.profile_id))) toast('Authorization revoked');
  };
  const connect = async () => { if (await run(() => browserApi.connect())) toast('Chrome is connected'); };
  const closeChrome = async () => {
    const ok = await confirmAction({ title: 'Quit the Direct Act Chrome window?', danger: true, confirmLabel: 'Quit Chrome',
      body: 'Tasks never close Chrome by themselves — this is only for when you want to. Unsaved work in that window may be lost.' });
    if (ok && await run(() => browserApi.close())) toast('Chrome was closed');
  };

  return (
    <div className="mx-auto w-full max-w-[1120px] px-4 pb-10 sm:px-8">
      <PageHeader icon={Globe2} title="Browser" subtitle="Direct Act works in a Chrome profile you choose. Pick one, authorize it once, and it stays signed in between tasks."
        actions={<Button size="sm" variant="ghost" onClick={refresh}><RefreshCw size={15} /> Refresh</Button>} />

      <div className="grid gap-6 lg:grid-cols-[1.1fr_1fr]">
        <section aria-labelledby="profiles-h" className="min-w-0">
          <h2 id="profiles-h" className="mb-3 font-sans text-sm font-semibold">Chrome profiles</h2>
          {!loaded && <div className="grid h-40 place-items-center"><Spinner size={22} className="text-ember" /></div>}
          {error && <p className="mb-3 rounded-ctl border border-danger/30 bg-danger-soft px-3 py-2.5 text-sm text-danger" role="alert">{error}</p>}
          {loaded && profiles.length === 0 && !error && (
            <div className="rounded-[16px] border border-dashed border-line p-5 text-sm text-muted">
              No Chrome profiles were found{userDataDir ? <> in <code className="break-all font-mono text-[12px]">{userDataDir}</code></> : ''}. Install Google Chrome and open it once, then refresh.
            </div>
          )}
          <ul className="space-y-2">
            {profiles.map((p) => (
              <li key={p.profile_id} className={cx('flex items-center gap-3 rounded-[16px] border bg-surface p-3.5', p.active ? 'border-ember/50' : 'border-line')}>
                <span className="grid size-10 shrink-0 place-items-center rounded-full font-display font-semibold text-white" style={{ background: colorFor(p.profile_id) }}>
                  {(p.display_name || 'C').charAt(0).toUpperCase()}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium">{p.display_name}</p>
                  <p className="truncate text-[12px] text-faint">{p.email || p.profile_id}</p>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {p.active && <Pill tone="live">Active</Pill>}
                    {p.authorized ? <Pill tone="ok">Authorized</Pill> : <Pill tone="muted">Not authorized</Pill>}
                  </div>
                </div>
                <div className="flex shrink-0 flex-col gap-1.5 sm:flex-row">
                  {!p.authorized && <Button size="sm" variant="primary" disabled={busy} onClick={() => authorize(p)}><ShieldCheck size={15} /> Authorize</Button>}
                  {p.authorized && !p.active && <Button size="sm" disabled={busy} onClick={() => run(() => browserApi.activate(p.profile_id))}>Use this</Button>}
                  {p.authorized && <Button size="sm" variant="ghost" disabled={busy} onClick={() => revoke(p)} aria-label={`Revoke ${p.display_name}`}><XCircle size={15} /><span className="hidden sm:inline">Revoke</span></Button>}
                </div>
              </li>
            ))}
          </ul>
          <ul className="mt-5 space-y-2 text-[13px] text-muted">
            <li className="flex gap-2"><CheckCircle2 size={16} className="mt-0.5 shrink-0 text-signal" />Your cookies and saved passwords are never read or exported.</li>
            <li className="flex gap-2"><CheckCircle2 size={16} className="mt-0.5 shrink-0 text-signal" />Chrome stays open after tasks, timeouts and cancellations.</li>
            <li className="flex gap-2"><CheckCircle2 size={16} className="mt-0.5 shrink-0 text-signal" />Sign-ins use Chrome’s own password manager — you pick the account.</li>
          </ul>
        </section>

        <section aria-labelledby="session-h" className="min-w-0 space-y-4">
          <h2 id="session-h" className="font-sans text-sm font-semibold">Session</h2>
          <div className="rounded-[18px] border border-line bg-surface p-5">
            <div className="flex items-center gap-3">
              <span className={cx('grid size-11 place-items-center rounded-[12px]', status?.connected ? 'bg-signal-soft text-signal' : 'bg-raised text-muted')}>
                <AppWindow size={22} />
              </span>
              <div className="min-w-0 flex-1">
                <p className="font-semibold">{status?.connected ? 'Chrome is connected' : active ? 'Chrome is not connected' : 'No profile selected'}</p>
                <p className="text-[13px] text-muted">
                  {status?.connected
                    ? `${active?.display_name ?? 'Profile'} · ${status.tabs} tab${status.tabs === 1 ? '' : 's'} open`
                    : active ? 'It connects automatically when a browser task starts, or connect now.' : 'Authorize a profile to enable browser tasks.'}
                </p>
              </div>
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              {active && !status?.connected && <Button variant="primary" loading={busy} onClick={connect}><Link2 size={16} /> Connect Chrome</Button>}
              {status?.connected && <Button variant="ghost" className="text-danger" disabled={busy} onClick={closeChrome}><Power size={16} /> Quit Chrome</Button>}
            </div>
          </div>
          <NetworkAccessCard />
          <div>
            <h3 className="mb-2.5 font-sans text-[12px] font-semibold uppercase tracking-[0.08em] text-faint">Latest view from a task</h3>
            <LiveView />
          </div>
        </section>
      </div>
    </div>
  );
}
