import ReactMarkdown, { defaultUrlTransform } from 'react-markdown';
import remarkGfm from 'remark-gfm';

/** Only http(s) and mailto links survive; everything else (javascript:, data:, file: …) is dropped. */
function safeUrl(url) {
  const out = defaultUrlTransform(url);
  return /^(https?:|mailto:)/i.test(out) ? out : '';
}

const components = {
  a: ({ href, children }) => (href
    ? <a href={href} target="_blank" rel="noreferrer noopener nofollow">{children}</a>
    : <span>{children}</span>),
  // Model output can be steered by web pages. A remote <img> would be fetched automatically and
  // could leak data in its URL, so images are shown as text only.
  img: ({ alt, src }) => (
    <span className="rounded bg-raised px-1.5 py-0.5 text-[0.9em] text-muted" title={src ? `Image not loaded: ${src}` : undefined}>
      [image{alt ? `: ${alt}` : ''} — not loaded]
    </span>
  ),
};

export default function Markdown({ children }) {
  return (
    <ReactMarkdown remarkPlugins={[remarkGfm]} components={components} urlTransform={safeUrl} skipHtml>
      {children}
    </ReactMarkdown>
  );
}
