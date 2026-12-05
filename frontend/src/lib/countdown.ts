/** Countdown helpers for server-side intervention deadlines (display only — the server enforces them). */

/** Backend timestamps are UTC without a zone suffix; treat them as UTC. */
export function parseServerTime(iso: string): number {
  if (!iso) return NaN;
  const hasZone = /[zZ]|[+-]\d{2}:?\d{2}$/.test(iso);
  return Date.parse(hasZone ? iso : `${iso}Z`);
}

/**
 * Whole seconds left until the server deadline, clamped to the request's
 * window (created_at → deadline_at) so clock differences can never show more
 * time than the server allows. Works after a page reload as well.
 */
export function secondsRemaining(createdAt: string, deadlineAt: string, nowMs: number = Date.now()): number {
  const created = parseServerTime(createdAt);
  const deadline = parseServerTime(deadlineAt);
  if (!Number.isFinite(created) || !Number.isFinite(deadline)) return 0;
  const windowMs = deadline - created;
  const leftMs = Math.min(windowMs, deadline - nowMs);
  return Math.max(0, Math.ceil(leftMs / 1000));
}
