import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ExternalLink, FileText, Play, Trash2 } from 'lucide-react';
import { Dialog } from '../../components/ui/Dialog.jsx';
import { Button } from '../../components/ui/Button.jsx';
import { Pill } from '../../components/ui/Pill.jsx';
import { Spinner } from '../../components/ui/Spinner.jsx';
import { memoryApi, errorMessage } from '../../lib/api.js';
import { canResume, EVENT_LABELS, memoryStatus } from '../../lib/taskModel.js';
import { cx, formatBytes, relativeTime } from '../../lib/format.js';

const EVENT_TONE = { failed: 'text-danger', verified: 'text-signal', outcome: 'text-signal', intervention: 'text-amber', user_response: 'text-ember', user_decision: 'text-ember' };

export function TaskDetail({ taskId, liveIds, onClose, onResume, onDelete }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const navigate = useNavigate();

  useEffect(() => {
    if (!taskId) return;
    setData(null); setError(null);
    memoryApi.task(taskId).then(setData).catch((e) => setError(errorMessage(e)));
  }, [taskId]);

  const t = data?.task;
  const st = t ? memoryStatus(t) : null;
  const events = (data?.events ?? []).filter((e) => e.kind !== 'checkpoint');

  return (
    <Dialog open={!!taskId} onClose={onClose} wide title={t ? t.instruction : 'Task'}
      description={t ? `${relativeTime(t.created_at)}${t.sites.length ? ' · ' + t.sites.slice(0, 4).join(', ') : ''}` : undefined}
      footer={t && (
        <>
          <Button variant="ghost" className="text-danger" onClick={() => onDelete(t)}><Trash2 size={16} /> Delete</Button>
          <div className="flex-1" />
          {canResume(t, liveIds) && <Button variant="primary" onClick={() => onResume(t)}><Play size={16} /> Continue task</Button>}
        </>
      )}>
      {!data && !error && <div className="grid h-40 place-items-center"><Spinner size={22} className="text-ember" /></div>}
      {error && <p className="rounded-ctl bg-danger-soft px-3 py-2 text-sm text-danger">{error}</p>}
      {t && (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-2">
            <Pill tone={st.tone}>{st.text}</Pill>
            {t.resumed_from && <Pill tone="muted">Continued from an earlier task</Pill>}
          </div>
          {t.outcome_summary && (
            <div className="rounded-[14px] border border-line bg-surface p-4">
              <p className="mb-1 text-[11px] font-semibold uppercase tracking-[0.08em] text-faint">{t.verified ? 'Verified result' : 'Result (not verified)'}</p>
              <p className="whitespace-pre-wrap text-[14.5px] leading-relaxed">{t.outcome_summary}</p>
            </div>
          )}
          {t.error && t.status !== 'completed' && <p className="text-sm text-muted">Stopped because: {t.error}</p>}
          {data.artifacts.length > 0 && (
            <div>
              <h3 className="mb-2 font-sans text-sm font-semibold">Documents & files</h3>
              <ul className="space-y-1.5">
                {data.artifacts.map((a) => (
                  <li key={a.id}>
                    <button onClick={() => { onClose(); navigate(`/app/documents?doc=${a.id}`); }}
                      className="flex w-full items-center gap-3 rounded-ctl border border-line bg-surface px-3 py-2.5 text-left hover:border-line-strong">
                      <FileText size={17} className="shrink-0 text-ember" />
                      <span className="min-w-0 flex-1 truncate text-sm">{a.filename}</span>
                      <span className="shrink-0 text-[12px] text-faint">{[a.page_count && `${a.page_count} p.`, formatBytes(a.size)].filter(Boolean).join(' · ')}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
          <div>
            <h3 className="mb-2 font-sans text-sm font-semibold">What happened</h3>
            <ol className="trace space-y-3">
              {events.map((e) => (
                <li key={e.id} className="relative pl-9">
                  <span className="absolute left-[7px] top-1.5 size-2.5 rounded-full border-2 border-surface bg-ember ring-2 ring-surface" aria-hidden="true" />
                  <p className={cx('text-[11px] font-semibold uppercase tracking-[0.06em]', EVENT_TONE[e.kind] ?? 'text-faint')}>{EVENT_LABELS[e.kind] ?? e.kind}</p>
                  <p className="whitespace-pre-wrap break-words text-[13.5px] leading-snug">{e.summary.slice(0, 600)}</p>
                  {e.url && (
                    <a href={e.url} target="_blank" rel="noreferrer noopener" className="mt-0.5 inline-flex max-w-full items-center gap-1 truncate text-[12px] text-faint hover:text-ember">
                      <ExternalLink size={11} className="shrink-0" /><span className="truncate">{e.url}</span>
                    </a>
                  )}
                </li>
              ))}
            </ol>
          </div>
        </div>
      )}
    </Dialog>
  );
}
