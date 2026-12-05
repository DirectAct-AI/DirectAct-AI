import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { ArrowLeft, Download, Play, RefreshCw, Search, Trash2 } from 'lucide-react';
import { useAppStore } from '../../store/appStore';
import {
  EVENT_LABELS, canResume, deleteAllMemory, deleteMemoryTask, downloadArtifact, formatWhen, getMemoryTask,
  listMemoryTasks, provenanceLabel, searchMemory, statusLabel,
  type MemorySearchHit, type MemoryTask, type MemoryTaskDetail,
} from '../../lib/memoryApi';

const TONE: Record<string, string> = {
  ok: 'var(--success, #22c55e)', warn: 'var(--warning, #f59e0b)', bad: 'var(--error, #ef4444)', info: 'var(--text-muted, #94a3b8)',
};

const chip = (color: string): React.CSSProperties => ({
  display: 'inline-block', padding: '1px 7px', borderRadius: 99, fontSize: 10, fontWeight: 600,
  color, border: `1px solid ${color}55`, background: `${color}18`, whiteSpace: 'nowrap',
});
const btn: React.CSSProperties = {
  display: 'inline-flex', alignItems: 'center', gap: 4, fontSize: 11, padding: '4px 8px', borderRadius: 6,
  border: '1px solid var(--border, #334155)', background: 'transparent', color: 'inherit', cursor: 'pointer',
};

interface Props {
  onResumeTask: (taskId: string, instruction: string) => void;
}

/** Browser-activity history: search, inspect, continue and delete remembered tasks. */
export const HistoryPanel: React.FC<Props> = ({ onResumeTask }) => {
  const activeTasks = useAppStore((s) => s.activeTasks);
  const [tasks, setTasks] = useState<MemoryTask[]>([]);
  const [hits, setHits] = useState<MemorySearchHit[] | null>(null);
  const [query, setQuery] = useState('');
  const [detail, setDetail] = useState<MemoryTaskDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const liveIds = useMemo(() => new Set(Object.keys(activeTasks || {})), [activeTasks]);

  const refresh = useCallback(async () => {
    setLoading(true); setError(null);
    try { setTasks(await listMemoryTasks()); }
    catch { setError('Could not load your history.'); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  const runSearch = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!query.trim()) { setHits(null); return; }
    setLoading(true); setError(null);
    try { setHits(await searchMemory(query.trim())); }
    catch { setError('Search failed.'); }
    finally { setLoading(false); }
  };

  const open = async (id: string) => {
    setLoading(true); setError(null);
    try { setDetail(await getMemoryTask(id)); }
    catch { setError('That task is no longer in your history.'); }
    finally { setLoading(false); }
  };

  const remove = async (t: MemoryTask) => {
    if (!window.confirm(`Delete this task and everything remembered about it?\n\n${t.instruction.slice(0, 160)}\n\nThis cannot be undone.`)) return;
    await deleteMemoryTask(t.id);
    setDetail(null); setHits(null);
    await refresh();
  };

  const removeAll = async () => {
    if (!window.confirm('Delete your ENTIRE DirectAct history (tasks, remembered pages, documents and downloaded files)? This cannot be undone.')) return;
    await deleteAllMemory();
    setDetail(null); setHits(null);
    await refresh();
  };

  if (detail) {
    const t = detail.task;
    const st = statusLabel(t);
    return (
      <div style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 10, fontSize: 12 }}>
        <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
          <button style={btn} onClick={() => setDetail(null)}><ArrowLeft size={12} /> Back</button>
          <span style={{ flex: 1 }} />
          {canResume(t, liveIds, t.id) && (
            <button style={btn} onClick={() => onResumeTask(t.id, t.instruction)} title="Continue from the saved checkpoint">
              <Play size={12} /> Continue
            </button>
          )}
          <button style={{ ...btn, color: TONE.bad }} onClick={() => remove(t)}><Trash2 size={12} /> Delete</button>
        </div>
        <div style={{ fontWeight: 600 }}>{t.instruction}</div>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
          <span style={chip(TONE[st.tone])}>{st.text}</span>
          <span style={{ color: TONE.info }}>{formatWhen(t.created_at)}</span>
          {t.sites.map((s) => <span key={s} style={chip(TONE.info)}>{s}</span>)}
        </div>
        {t.outcome_summary && (
          <div style={{ whiteSpace: 'pre-wrap', padding: 8, borderRadius: 6, border: '1px solid var(--border, #334155)' }}>
            {t.outcome_summary}
          </div>
        )}
        {t.error && <div style={{ color: TONE.bad }}>Stopped: {t.error}</div>}
        {detail.artifacts.length > 0 && (
          <div>
            <div style={{ fontWeight: 600, marginBottom: 4 }}>Documents & files</div>
            {detail.artifacts.map((a) => (
              <div key={a.id} style={{ display: 'flex', gap: 6, alignItems: 'center', padding: '2px 0' }}>
                <span>{a.filename}</span>
                {a.page_count ? <span style={{ color: TONE.info }}>{a.page_count} p.</span> : null}
                {a.available && <button style={btn} onClick={() => downloadArtifact(a)}><Download size={11} /> Open file</button>}
                {!a.available && a.source_url && (
                  <a href={a.source_url} target="_blank" rel="noreferrer noopener" style={{ fontSize: 11 }}>source</a>
                )}
              </div>
            ))}
          </div>
        )}
        <div>
          <div style={{ fontWeight: 600, marginBottom: 4 }}>What happened</div>
          {detail.events.filter((e) => e.kind !== 'checkpoint').map((e) => (
            <div key={e.id} style={{ display: 'flex', gap: 8, padding: '3px 0', borderBottom: '1px dashed var(--border, #33415555)' }}>
              <span style={{ ...chip(e.kind === 'failed' ? TONE.bad : e.kind === 'verified' ? TONE.ok : TONE.info), minWidth: 74, textAlign: 'center' }}>
                {EVENT_LABELS[e.kind] ?? e.kind}
              </span>
              <span style={{ flex: 1, whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>{e.summary.slice(0, 400)}</span>
            </div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 10, fontSize: 12 }}>
      <form onSubmit={runSearch} style={{ display: 'flex', gap: 6 }}>
        <input
          id="history-search" value={query} onChange={(e) => setQuery(e.target.value)}
          placeholder="Search your history (e.g. invoice, flight, contract page 2)"
          style={{ flex: 1, padding: '6px 8px', borderRadius: 6, border: '1px solid var(--border, #334155)',
                   background: 'transparent', color: 'inherit', fontSize: 12 }}
        />
        <button type="submit" style={btn}><Search size={12} /></button>
        <button type="button" style={btn} onClick={() => { setQuery(''); setHits(null); void refresh(); }} title="Refresh">
          <RefreshCw size={12} className={loading ? 'spin' : ''} />
        </button>
      </form>
      {error && <div style={{ color: TONE.bad }}>{error}</div>}

      {hits !== null ? (
        hits.length === 0 ? <div style={{ color: TONE.info }}>Nothing in your history matches “{query}”.</div> : (
          hits.map((h) => (
            <button key={`${h.kind}-${h.id}`} onClick={() => h.task_id && open(h.task_id)}
                    style={{ ...btn, display: 'block', textAlign: 'left', width: '100%', padding: 8 }}>
              <div style={{ fontWeight: 600 }}>{h.title}</div>
              {h.snippet && <div style={{ color: TONE.info, marginTop: 2 }}>{h.snippet}</div>}
              <div style={{ marginTop: 4, display: 'flex', gap: 6 }}>
                <span style={chip(h.provenance === 'verified' ? TONE.ok : TONE.info)}>{provenanceLabel(h.provenance)}</span>
                <span style={{ color: TONE.info }}>{formatWhen(h.created_at)}</span>
              </div>
            </button>
          ))
        )
      ) : tasks.length === 0 && !loading ? (
        <div style={{ color: TONE.info }}>
          No tasks yet. Everything you ask DirectAct to do in the browser is remembered here — only for you — so you can
          search it, continue unfinished work, or delete it.
        </div>
      ) : (
        tasks.map((t) => {
          const st = statusLabel(t);
          return (
            <div key={t.id} style={{ display: 'flex', gap: 6, alignItems: 'flex-start', padding: 8, borderRadius: 6,
                                     border: '1px solid var(--border, #334155)' }}>
              <button onClick={() => open(t.id)} style={{ all: 'unset', cursor: 'pointer', flex: 1 }}>
                <div style={{ fontWeight: 600 }}>{t.instruction.slice(0, 140)}</div>
                <div style={{ marginTop: 4, display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                  <span style={chip(TONE[st.tone])}>{st.text}</span>
                  <span style={{ color: TONE.info }}>{formatWhen(t.created_at)}</span>
                  {t.sites.slice(0, 3).map((s) => <span key={s} style={chip(TONE.info)}>{s}</span>)}
                </div>
              </button>
              {canResume(t, liveIds, t.id) && (
                <button style={btn} onClick={() => onResumeTask(t.id, t.instruction)} title="Continue"><Play size={12} /></button>
              )}
              <button style={{ ...btn, color: TONE.bad }} onClick={() => remove(t)} title="Delete"><Trash2 size={12} /></button>
            </div>
          );
        })
      )}
      {tasks.length > 0 && hits === null && (
        <button style={{ ...btn, color: TONE.bad, alignSelf: 'flex-start' }} onClick={removeAll}>
          <Trash2 size={12} /> Delete all history
        </button>
      )}
    </div>
  );
};
