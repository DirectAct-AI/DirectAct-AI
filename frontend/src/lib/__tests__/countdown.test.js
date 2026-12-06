import { describe, expect, it } from 'vitest';
import { formatClock, parseServerTime, secondsRemaining } from '../countdown.js';

describe('countdown', () => {
  const created = '2026-12-05T10:00:00';
  const deadline = '2026-12-05T10:02:00';
  it('treats naive server times as UTC', () => {
    expect(parseServerTime(created)).toBe(Date.parse('2026-12-05T10:00:00Z'));
  });
  it('counts down the 120 s window and never shows more than the window', () => {
    expect(secondsRemaining(created, deadline, Date.parse('2026-12-05T10:00:30Z'))).toBe(90);
    expect(secondsRemaining(created, deadline, Date.parse('2026-12-05T09:00:00Z'))).toBe(120);
    expect(secondsRemaining(created, deadline, Date.parse('2026-12-05T10:05:00Z'))).toBe(0);
  });
  it('formats m:ss', () => {
    expect(formatClock(120)).toBe('2:00');
    expect(formatClock(9)).toBe('0:09');
  });
});
