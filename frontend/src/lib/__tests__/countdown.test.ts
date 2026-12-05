import { describe, expect, it } from 'vitest';
import { parseServerTime, secondsRemaining } from '../countdown';

describe('countdown', () => {
  const created = '2026-12-05T10:00:00';
  const deadline = '2026-12-05T10:02:00';
  const t0 = Date.parse('2026-12-05T10:00:00Z');

  it('treats zone-less server timestamps as UTC', () => {
    expect(parseServerTime(created)).toBe(t0);
    expect(parseServerTime('2026-12-05T10:00:00Z')).toBe(t0);
  });

  it('counts down the 120 s window', () => {
    expect(secondsRemaining(created, deadline, t0)).toBe(120);
    expect(secondsRemaining(created, deadline, t0 + 30_500)).toBe(90);
    expect(secondsRemaining(created, deadline, t0 + 120_000)).toBe(0);
    expect(secondsRemaining(created, deadline, t0 + 500_000)).toBe(0);
  });

  it('never shows more than the server window even with a slow local clock', () => {
    expect(secondsRemaining(created, deadline, t0 - 60_000)).toBe(120);
  });

  it('returns 0 for invalid input', () => {
    expect(secondsRemaining('', '', t0)).toBe(0);
  });
});
