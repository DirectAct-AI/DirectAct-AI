import { useEffect, useState } from 'react';
import { Network, Plus, X } from 'lucide-react';
import { Button } from '../../components/ui/Button.jsx';
import { confirmAction } from '../../components/ui/Confirm.jsx';
import { toast } from '../../components/ui/Toast.jsx';
import { browserApi, errorMessage } from '../../lib/api.js';

const ENTRY_RE = /^(\[[0-9a-fA-F:.]+\]|[A-Za-z0-9.-]+):\d{1,5}$/;

/** Private-network sites (router, NAS, local dev server) Direct Act may open without asking each time. */
export function NetworkAccessCard() {
  const [entries, setEntries] = useState(null);
  const [draft, setDraft] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    browserApi.networkAllowlist().then(setEntries).catch((e) => { setEntries([]); setErr(errorMessage(e)); });
  }, []);

  const save = async (next) => {
    setBusy(true); setErr('');
    try { setEntries(await browserApi.setNetworkAllowlist(next)); return true; }
    catch (e) { setErr(errorMessage(e)); return false; }
    finally { setBusy(false); }
  };
  const add = async (ev) => {
    ev.preventDefault();
    const value = draft.trim().toLowerCase();
    if (!ENTRY_RE.test(value)) { setErr('Enter a host and port, for example 192.168.1.1:80 or nas.local:5000.'); return; }
    const ok = await confirmAction({ title: `Always allow ${value}?`, confirmLabel: 'Allow',
      body: 'Direct Act will open this address on your private network without asking first. Only add devices and services you trust. Cloud metadata and link-local addresses can never be added.' });
    if (ok && await save([...(entries || []), value])) { setDraft(''); toast(`${value} allowed`); }
  };

  return (
    <div className="rounded-[18px] border border-line bg-surface p-5">
      <div className="flex items-center gap-3">
        <span className="grid size-11 place-items-center rounded-[12px] bg-raised text-muted"><Network size={22} /></span>
        <div className="min-w-0 flex-1">
          <p className="font-semibold">Private network access</p>
          <p className="text-[13px] text-muted">Addresses on your home or office network are blocked unless you approve them in a task or list them here.</p>
        </div>
      </div>
      {err && <p className="mt-3 rounded-ctl border border-danger/30 bg-danger-soft px-3 py-2 text-sm text-danger" role="alert">{err}</p>}
      <ul className="mt-3 space-y-1.5" aria-label="Always-allowed private addresses">
        {entries?.length === 0 && <li className="text-[13px] text-faint">Nothing is always allowed.</li>}
        {entries?.map((e) => (
          <li key={e} className="flex items-center justify-between gap-2 rounded-ctl border border-line px-3 py-2">
            <code className="truncate font-mono text-[13px]">{e}</code>
            <Button size="sm" variant="ghost" disabled={busy} aria-label={`Remove ${e}`} onClick={() => save(entries.filter((x) => x !== e))}><X size={15} /></Button>
          </li>
        ))}
      </ul>
      <form onSubmit={add} className="mt-3 flex gap-2">
        <label htmlFor="allow-entry" className="sr-only">Host and port</label>
        <input id="allow-entry" value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="192.168.1.1:80"
          className="h-10 min-w-0 flex-1 rounded-ctl border border-line bg-surface px-3 font-mono text-[13px] outline-none focus:border-ember" />
        <Button type="submit" size="sm" disabled={busy || !draft.trim()}><Plus size={15} /> Add</Button>
      </form>
    </div>
  );
}
