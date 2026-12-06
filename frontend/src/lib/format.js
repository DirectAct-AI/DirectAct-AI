import { parseServerTime } from './countdown.js';

export const cx = (...parts) => parts.flat().filter(Boolean).join(' ');

/** Parse backend (naive UTC) or ISO timestamps. */
export function toDate(value) {
  if (!value) return null;
  if (value instanceof Date) return value;
  const ms = parseServerTime(String(value));
  return Number.isFinite(ms) ? new Date(ms) : null;
}

export function relativeTime(value, now = new Date()) {
  const d = toDate(value);
  if (!d) return '';
  const sec = Math.round((now.getTime() - d.getTime()) / 1000);
  if (sec < 45) return 'just now';
  const min = Math.round(sec / 60);
  if (min < 60) return `${min} min ago`;
  const hrs = Math.round(min / 60);
  if (hrs < 24) return `${hrs} h ago`;
  const days = Math.round(hrs / 24);
  if (days === 1) return 'yesterday';
  if (days < 7) return `${days} days ago`;
  return d.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: d.getFullYear() === now.getFullYear() ? undefined : 'numeric' });
}

export function shortTime(value) {
  const d = toDate(value);
  return d ? d.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' }) : '';
}

export function hostOf(url) {
  try { return new URL(url).hostname.replace(/^www\./, ''); } catch { return ''; }
}

export function formatBytes(n) {
  if (!Number.isFinite(n) || n <= 0) return '';
  const units = ['B', 'KB', 'MB', 'GB'];
  let i = 0;
  let v = n;
  while (v >= 1024 && i < units.length - 1) { v /= 1024; i += 1; }
  return `${v < 10 && i > 0 ? v.toFixed(1) : Math.round(v)} ${units[i]}`;
}

export function initials(name = '') {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return ((parts[0]?.[0] ?? '') + (parts[1]?.[0] ?? '')).toUpperCase() || 'D';
}

/** Strip internal planner artifacts the backend may stream. */
export function cleanAssistantText(text = '') {
  return text
    .replace(/```action_plan\s*[\s\S]*?```/gi, '')
    .replace(/```json\s*\{[\s\S]*?"steps"[\s\S]*?```/gi, '')
    .trim();
}

/** Split Direct Act's page-tagged extraction ("[page 3] …") into pages. */
export function parsePages(content = '') {
  if (!content) return [];
  const parts = content.split(/\[page (\d+)\]\s*/).slice(1);
  const pages = [];
  for (let i = 0; i < parts.length; i += 2) pages.push({ n: Number(parts[i]), text: (parts[i + 1] ?? '').trim() });
  return pages.length ? pages : [{ n: 1, text: content.trim() }];
}
