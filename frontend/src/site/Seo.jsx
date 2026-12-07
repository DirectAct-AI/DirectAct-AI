import { useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { pageMeta } from './pages.js';

function setMeta(attr, key, content) {
  let el = document.head.querySelector(`meta[${attr}="${key}"]`);
  if (!el) {
    el = document.createElement('meta');
    el.setAttribute(attr, key);
    document.head.appendChild(el);
  }
  el.setAttribute('content', content);
}

function setCanonical(href) {
  let el = document.head.querySelector('link[rel="canonical"]');
  if (!el) {
    el = document.createElement('link');
    el.setAttribute('rel', 'canonical');
    document.head.appendChild(el);
  }
  el.setAttribute('href', href);
}

/** Per-page title, description, canonical and social tags (updates the tags index.html ships with). */
export default function Seo({ title, description, noindex = false }) {
  const { pathname } = useLocation();
  const meta = pageMeta(pathname);
  const t = title || meta?.title || 'Direct Act';
  const d = description || meta?.description || '';

  useEffect(() => {
    document.title = t;
    const url = window.location.origin + pathname;
    if (d) {
      setMeta('name', 'description', d);
      setMeta('property', 'og:description', d);
      setMeta('name', 'twitter:description', d);
    }
    setMeta('property', 'og:title', t);
    setMeta('name', 'twitter:title', t);
    setMeta('property', 'og:url', url);
    setMeta('property', 'og:image', window.location.origin + '/og-image.png');
    setMeta('name', 'twitter:image', window.location.origin + '/og-image.png');
    setMeta('name', 'robots', noindex ? 'noindex' : 'index, follow');
    setCanonical(url);
  }, [t, d, pathname, noindex]);

  return null;
}
