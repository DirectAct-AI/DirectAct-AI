import { useEffect } from 'react';
import { CheckCircle2, AppWindow, Copy, Globe2, Link2, Power, RefreshCw, ShieldCheck, Unplug, XCircle } from 'lucide-react';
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
  const { profiles, status, loaded, error, busy, refresh, run, userDataDir, connectionMode, existingChrome } = useBrowser();
  const active = profiles.find((p) => p.active);
  const existing = connectionMode !== 'managed';
  useEffect(() => { document.title = 'Browser — Direct Act'; refresh(); }, [refresh]);

  const authorize = async (p) => {
    const ok = await confirmAction({
      title: `Use “${p.display_name}” with Direct Act?`, confirmLabel: 'Authorize profile',
      body: existing
        ? 'Direct Act will work in your own running Chrome, in this profile, where you are already signed in. Chrome asks you to Allow each connection, and Direct Act only uses the tabs it opens itself.\n\nDirect Act never reads, exports or stores your cookies or saved passwords, and it never closes your Chrome.'
        : 'Direct Act opens its own Chrome window for this profile, in a separate profile folder (Chrome doesn’t allow automating your everyday profile folder directly). Sign in to your sites there once.\n\nDirect Act never reads, exports or stores your cookies or saved passwords, and it never closes Chrome when a task ends.',
    });
    if (ok && await run(() => browserApi.authorize(p.profile_id))) toast(`“${p.display_name}” authorized`);
  };
  const revoke = async (p) => {
    const ok = await confirmAction({ title: `Stop using “${p.display_name}”?`, confirmLabel: 'Revoke', danger: true,
      body: 'Direct Act won’t use this profile for tasks until you authorize it again. Its Chrome window is not closed.' });
    if (ok && await run(() => browserApi.revoke(p.profile_id))) toast('Authorization revoked');
  };
  const connect = async () => {
    if (existing) toast('Check Chrome: click Allow when it asks about remote debugging.');
    if (await run(() => browserApi.connect())) toast('Chrome is connected');
  };
  const chooseMode = async (mode) => {
    if (mode === connectionMode) return;
    if (mode === 'managed') {
      const ok = await confirmAction({
        title: 'Use a separate Direct Act Chrome profile?', confirmLabel: 'Use separate profile',
        body: 'Direct Act will open its own Chrome window with a separate, empty profile folder. You are not signed in there until you sign in again.\n\nChoose this only if you don’t want Direct Act in your everyday Chrome.',
      });
      if (!ok) return;
    }
    if (await run(() => browserApi.setMode(mode))) toast(mode === 'managed' ? 'Using a separate Direct Act profile' : 'Using your own Chrome');
  };
  const copyInspect = async () => {
    try { await navigator.clipboard.writeText('chrome://inspect/#remote-debugging'); toast('Copied. Paste it into Chrome’s address bar.'); }
    catch { toast('Type chrome://inspect/#remote-debugging into Chrome’s address bar.'); }
  };
  const disconnect = async () => {
    const ok = await confirmAction({ title: 'Disconnect Direct Act from your Chrome?', confirmLabel: 'Disconnect',
      body: 'Chrome and all your windows stay open. Direct Act stops controlling it until you connect again.' });
    if (ok && await run(() => browserApi.close())) toast('Disconnected. Chrome is still open.');
  };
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
          <div className="rounded-[18px] border border-line bg-surface p-5" role="radiogroup" aria-label="Which Chrome Direct Act uses">
            <p className="mb-3 text-sm font-semibold">Which Chrome Direct Act uses</p>
            <div className="grid gap-2 sm:grid-cols-2">
              {[
                ['existing', 'Your own Chrome', 'The profile you already use, with your existing sign-ins. Chrome asks you to Allow it.'],
                ['managed', 'Separate Direct Act profile', 'A separate Chrome window and folder. You sign in there once.'],
              ].map(([value, label, hint]) => (
                <button key={value} type="button" role="radio" aria-checked={connectionMode === value} disabled={busy}
                  onClick={() => chooseMode(value)}
                  className={cx('rounded-[14px] border p-3 text-left transition', connectionMode === value ? 'border-ember/60 bg-ember/5' : 'border-line hover:border-ember/30')}>
                  <span className="block text-sm font-medium">{label}</span>
                  <span className="mt-1 block text-[12.5px] text-muted">{hint}</span>
                </button>
              ))}
            </div>
            {existing && existingChrome && !status?.connected && (
              <div className="mt-4 rounded-[12px] bg-raised p-3.5 text-[13px] text-muted">
                {existingChrome.owner_is_other_account ? (
                  <p className="text-danger">Your Chrome is connected to a different Direct Act account on this computer. It must disconnect first.</p>
                ) : existingChrome.debugging_enabled ? (
                  <p className="flex gap-2"><CheckCircle2 size={16} className="mt-0.5 shrink-0 text-signal" />Chrome allows connection requests. When you connect, click <b>Allow</b> in Chrome.</p>
                ) : (
                  <>
                    <p className="mb-2 font-medium text-text">One-time step in Chrome (version 144 or newer):</p>
                    <ol className="list-decimal space-y-1 pl-5">
                      <li>Open <code className="break-all font-mono text-[12px]">chrome://inspect/#remote-debugging</code> in your Chrome.</li>
                      <li>Turn on <b>Allow remote debugging for this browser instance</b>.</li>
                      <li>Come back and press <b>Connect Chrome</b>, then click <b>Allow</b> in Chrome.</li>
                    </ol>
                    <Button size="sm" variant="ghost" className="mt-2" onClick={copyInspect}><Copy size={14} /> Copy address</Button>
                  </>
                )}
              </div>
            )}
          </div>
          <div className="rounded-[18px] border border-line bg-surface p-5">
            <div className="flex items-center gap-3">
              <span className={cx('grid size-11 place-items-center rounded-[12px]', status?.connected ? 'bg-signal-soft text-signal' : 'bg-raised text-muted')}>
                <AppWindow size={22} />
              </span>
              <div className="min-w-0 flex-1">
                <p className="font-semibold">{status?.connected ? (existing ? 'Connected to your Chrome' : 'Chrome is connected') : active ? 'Chrome is not connected' : 'No profile selected'}</p>
                <p className="text-[13px] text-muted">
                  {status?.connected
                    ? `${active?.display_name ?? 'Profile'} · ${status.tabs} Direct Act tab${status.tabs === 1 ? '' : 's'}${status.browser_version ? ` · Chrome ${status.browser_version.split('.')[0]}` : ''}`
                    : active ? 'It connects automatically when a browser task starts, or connect now.' : 'Authorize a profile to enable browser tasks.'}
                </p>
              </div>
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              {active && !status?.connected && <Button variant="primary" loading={busy} onClick={connect}><Link2 size={16} /> Connect Chrome</Button>}
              {status?.connected && existing && <Button variant="ghost" disabled={busy} onClick={disconnect}><Unplug size={16} /> Disconnect</Button>}
              {status?.connected && !existing && <Button variant="ghost" className="text-danger" disabled={busy} onClick={closeChrome}><Power size={16} /> Quit Chrome</Button>}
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
