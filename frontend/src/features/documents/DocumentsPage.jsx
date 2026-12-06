import { useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Download, ExternalLink, FileText, FileDown, MessageSquarePlus, Search, ChevronLeft, ChevronRight, Eye, AlignLeft } from 'lucide-react';
import { PageHeader } from '../../components/ui/PageHeader.jsx';
import { EmptyState } from '../../components/ui/EmptyState.jsx';
import { Spinner } from '../../components/ui/Spinner.jsx';
import { Button } from '../../components/ui/Button.jsx';
import { Pill } from '../../components/ui/Pill.jsx';
import { toast } from '../../components/ui/Toast.jsx';
import { memoryApi, errorMessage } from '../../lib/api.js';
import { cx, formatBytes, hostOf, parsePages, relativeTime } from '../../lib/format.js';
import { useApp } from '../../store/app.js';

export default function DocumentsPage() {
  const [params, setParams] = useSearchParams();
  const selected = params.get('doc');
  const [items, setItems] = useState(null);
  const [error, setError] = useState(null);
  const [q, setQ] = useState('');

  useEffect(() => { document.title = 'Documents — Direct Act'; }, []);
  useEffect(() => { memoryApi.artifacts().then(setItems).catch((e) => setError(errorMessage(e))); }, []);

  const shown = useMemo(() => {
    const s = q.trim().toLowerCase();
    return (items ?? []).filter((a) => !s || `${a.filename} ${a.task_instruction ?? ''} ${a.source_url ?? ''}`.toLowerCase().includes(s));
  }, [items, q]);

  const select = (id) => setParams(id ? { doc: id } : {}, { replace: false });

  return (
    <div className="mx-auto w-full max-w-[1240px] px-4 pb-10 sm:px-8">
      <div className={cx(selected && 'hidden lg:block')}>
        <PageHeader icon={FileText} title="Documents" subtitle="PDFs and pages Direct Act read for you, and files it downloaded — with the text it extracted and page references." />
      </div>
      {error && <p className="rounded-ctl bg-danger-soft px-4 py-3 text-sm text-danger">{error}</p>}
      {!items && !error && <div className="grid h-48 place-items-center"><Spinner size={22} className="text-ember" /></div>}
      {items && items.length === 0 && (
        <EmptyState icon={FileText} title="No documents yet">
          Ask Direct Act to read a PDF or download a file — for example “Open this contract PDF and find the notice period”. It appears here with its pages.
        </EmptyState>
      )}
      {items && items.length > 0 && (
        <div className="grid gap-6 lg:grid-cols-[340px_1fr]">
          <div className={cx('min-w-0', selected && 'hidden lg:block')}>
            <div className="relative mb-3">
              <Search size={16} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-faint" />
              <label htmlFor="doc-filter" className="sr-only">Filter documents</label>
              <input id="doc-filter" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter by name, task or site"
                className="h-11 w-full rounded-ctl border border-line bg-surface pl-10 pr-3 text-[15px] outline-none placeholder:text-faint focus:border-ember" />
            </div>
            <ul className="space-y-2">
              {shown.map((a) => (
                <li key={a.id}>
                  <button onClick={() => select(a.id)} aria-current={selected === a.id ? 'true' : undefined}
                    className={cx('flex w-full items-start gap-3 rounded-[14px] border p-3.5 text-left transition-colors',
                      selected === a.id ? 'border-ember bg-ember-soft/40' : 'border-line bg-surface hover:border-line-strong')}>
                    <span className="grid size-10 shrink-0 place-items-center rounded-[10px] bg-raised text-ember">
                      {a.kind === 'download' ? <FileDown size={18} /> : <FileText size={18} />}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-medium">{a.filename}</span>
                      <span className="mt-0.5 block truncate text-[12px] text-faint">
                        {[a.page_count && `${a.page_count} page${a.page_count === 1 ? '' : 's'}`, formatBytes(a.size), hostOf(a.source_url), relativeTime(a.created_at)].filter(Boolean).join(' · ')}
                      </span>
                    </span>
                  </button>
                </li>
              ))}
              {shown.length === 0 && <li className="px-2 py-6 text-sm text-muted">No documents match “{q}”.</li>}
            </ul>
          </div>
          <div className={cx('min-w-0', !selected && 'hidden lg:block')}>
            {selected ? <DocumentViewer id={selected} onBack={() => select(null)} /> : (
              <div className="grid h-full min-h-[320px] place-items-center rounded-[18px] border border-dashed border-line p-6 text-center text-sm text-muted">
                Select a document to preview it, read its pages or ask about it.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function DocumentViewer({ id, onBack }) {
  const navigate = useNavigate();
  const [doc, setDoc] = useState(null);
  const [error, setError] = useState(null);
  const [tab, setTab] = useState('text');
  const [page, setPage] = useState(0);
  const [find, setFind] = useState('');
  const [fileUrl, setFileUrl] = useState(null);
  const [fileBusy, setFileBusy] = useState(false);

  useEffect(() => {
    setDoc(null); setError(null); setPage(0); setFind('');
    setFileUrl((u) => { if (u) URL.revokeObjectURL(u); return null; });
    memoryApi.artifact(id).then((d) => { setDoc(d); setTab(d.available && d.mime === 'pdf' ? 'preview' : 'text'); })
      .catch((e) => setError(errorMessage(e)));
  }, [id]);
  useEffect(() => () => { if (fileUrl) URL.revokeObjectURL(fileUrl); }, [fileUrl]);

  const getFile = async () => {
    if (fileUrl) return fileUrl;
    setFileBusy(true);
    try {
      const blob = await memoryApi.artifactBlob(id);
      const typed = doc?.mime === 'pdf' ? new Blob([blob], { type: 'application/pdf' }) : blob;
      const url = URL.createObjectURL(typed);
      setFileUrl(url);
      return url;
    } catch (e) {
      toast(errorMessage(e, 'The file is no longer stored.'), 'bad');
      return null;
    } finally { setFileBusy(false); }
  };

  useEffect(() => { if (doc && tab === 'preview' && doc.available && !fileUrl) getFile(); }, [doc, tab]); // eslint-disable-line react-hooks/exhaustive-deps

  const download = async () => {
    const url = await getFile();
    if (!url) return;
    const a = document.createElement('a');
    a.href = url; a.download = doc.filename; a.click();
  };

  const pages = useMemo(() => parsePages(doc?.content), [doc]);
  const matches = useMemo(() => {
    const s = find.trim().toLowerCase();
    return s.length > 1 ? pages.filter((p) => p.text.toLowerCase().includes(s)).map((p) => p.n) : [];
  }, [pages, find]);

  const ask = () => {
    useApp.getState().setComposerDraft(`About the document “${doc.filename}”${doc.source_url ? ` (${doc.source_url})` : ''}: `);
    navigate('/app');
  };

  if (error) return <p className="rounded-ctl bg-danger-soft px-4 py-3 text-sm text-danger">{error}</p>;
  if (!doc) return <div className="grid h-64 place-items-center"><Spinner size={22} className="text-ember" /></div>;
  const current = pages[page];

  return (
    <article className="overflow-hidden rounded-[18px] border border-line bg-surface">
      <header className="border-b border-line p-4 sm:p-5">
        <button onClick={onBack} className="mb-3 flex items-center gap-1.5 text-sm text-muted hover:text-text lg:hidden"><ArrowLeft size={16} /> All documents</button>
        <h2 className="break-words font-sans text-lg font-semibold">{doc.title || doc.filename}</h2>
        <div className="mt-2 flex flex-wrap items-center gap-2 text-[12px] text-faint">
          <Pill tone="muted">{doc.kind === 'download' ? 'Downloaded file' : 'Read by Direct Act'}</Pill>
          {doc.page_count ? <span>{doc.page_count} page{doc.page_count === 1 ? '' : 's'}</span> : null}
          {doc.size ? <span>{formatBytes(doc.size)}</span> : null}
          <span>{relativeTime(doc.created_at)}</span>
        </div>
        {doc.task_instruction && <p className="mt-2 text-[13px] text-muted">From the task: “{doc.task_instruction}”</p>}
        <div className="mt-4 flex flex-wrap gap-2">
          <Button size="sm" variant="primary" onClick={ask}><MessageSquarePlus size={15} /> Ask about it</Button>
          {doc.available && <Button size="sm" onClick={download} loading={fileBusy}><Download size={15} /> Download</Button>}
          {doc.source_url && (
            <a href={doc.source_url} target="_blank" rel="noreferrer noopener"
              className="inline-flex h-9 items-center gap-1.5 rounded-[9px] border border-line px-3 text-[13px] font-medium hover:border-line-strong">
              <ExternalLink size={15} /> Open source
            </a>
          )}
        </div>
      </header>

      <div className="flex gap-1 border-b border-line px-3 pt-2" role="tablist">
        {[['preview', 'Preview', Eye, doc.available && doc.mime === 'pdf'], ['text', 'Extracted text', AlignLeft, true]].map(([k, label, Icon, enabled]) => (
          <button key={k} role="tab" aria-selected={tab === k} disabled={!enabled} onClick={() => setTab(k)}
            title={!enabled ? 'A preview needs the original PDF file — this document was read online and not stored' : undefined}
            className={cx('-mb-px flex h-10 items-center gap-1.5 border-b-2 px-3 text-[13px] font-medium disabled:opacity-40',
              tab === k ? 'border-ember text-text' : 'border-transparent text-muted hover:text-text')}>
            <Icon size={15} /> {label}
          </button>
        ))}
      </div>

      {tab === 'preview' && (
        <div className="bg-raised">
          {fileUrl ? <iframe title={`Preview of ${doc.filename}`} src={fileUrl} className="block h-[70dvh] min-h-[420px] w-full" /> : (
            <div className="grid h-[50dvh] place-items-center"><Spinner size={22} className="text-ember" /></div>
          )}
        </div>
      )}

      {tab === 'text' && (
        <div className="p-4 sm:p-5">
          {!doc.content ? (
            <p className="text-sm text-muted">No text could be extracted from this file{doc.kind === 'download' ? ' (it may not be a document Direct Act can read)' : ' (it may be a scanned image)'}.</p>
          ) : (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <div className="flex items-center gap-1">
                  <button aria-label="Previous page" disabled={page === 0} onClick={() => setPage((p) => p - 1)}
                    className="grid size-9 place-items-center rounded-ctl border border-line disabled:opacity-30"><ChevronLeft size={16} /></button>
                  <span className="min-w-[5.5rem] text-center font-mono text-[13px]">Page {current?.n} / {doc.page_count || pages.length}</span>
                  <button aria-label="Next page" disabled={page >= pages.length - 1} onClick={() => setPage((p) => p + 1)}
                    className="grid size-9 place-items-center rounded-ctl border border-line disabled:opacity-30"><ChevronRight size={16} /></button>
                </div>
                <div className="relative min-w-[12rem] flex-1">
                  <label htmlFor="doc-find" className="sr-only">Find in document</label>
                  <input id="doc-find" value={find} onChange={(e) => setFind(e.target.value)} placeholder="Find in this document"
                    className="h-9 w-full rounded-ctl border border-line bg-bg px-3 text-sm outline-none focus:border-ember" />
                </div>
              </div>
              {find.trim().length > 1 && (
                <p className="mt-2 text-[12.5px] text-muted">
                  {matches.length ? <>Found on page{matches.length === 1 ? '' : 's'}{' '}
                    {matches.map((n) => (
                      <button key={n} onClick={() => setPage(pages.findIndex((p) => p.n === n))} className="mx-0.5 rounded bg-ember-soft px-1.5 font-mono text-ember">{n}</button>
                    ))}</> : 'Not found in the extracted text.'}
                </p>
              )}
              <div className="mt-4 max-h-[60dvh] overflow-y-auto whitespace-pre-wrap rounded-[12px] bg-bg p-4 text-[14px] leading-relaxed">
                <Highlight text={current?.text ?? ''} term={find.trim()} />
              </div>
              <p className="mt-2 text-[11.5px] text-faint">Text as Direct Act extracted it. Long documents are stored up to about 20,000 characters.</p>
            </>
          )}
        </div>
      )}
    </article>
  );
}

function Highlight({ text, term }) {
  if (term.length < 2) return text;
  const re = new RegExp(`(${term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'ig');
  return text.split(re).map((part, i) => (i % 2 ? <mark key={i} className="rounded bg-ember-soft px-0.5 text-text">{part}</mark> : part));
}
