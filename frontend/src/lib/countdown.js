/** Countdown helpers for server-side intervention deadlines (display only — the server enforces them). */

/** Backend timestamps are UTC without a zone suffix; treat them as UTC. */
export function parseServerTime(iso) {
  if (!iso) return NaN;
  const hasZone = /[zZ]|[+-]\d{2}:?\d{2}$/.test(iso);
  return Date.parse(hasZone ? iso : `${iso}Z`);
}

/** Whole seconds left, clamped to the request's own window so a skewed clock never shows extra time. */
export function secondsRemaining(createdAt, deadlineAt, nowMs = Date.now()) {
  const created = parseServerTime(createdAt);
  const deadline = parseServerTime(deadlineAt);
  if (!Number.isFinite(created) || !Number.isFinite(deadline)) return 0;
  const windowMs = deadline - created;
  const leftMs = Math.min(windowMs, deadline - nowMs);
  return Math.max(0, Math.ceil(leftMs / 1000));
}

export function formatClock(seconds) {
  const s = Math.max(0, Math.floor(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}
