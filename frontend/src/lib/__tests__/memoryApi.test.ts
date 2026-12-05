import { describe, expect, it } from 'vitest';
import { canResume, formatWhen, provenanceLabel, statusLabel } from '../memoryApi';

describe('memory helpers', () => {
  it('labels status honestly (unverified completion is flagged)', () => {
    expect(statusLabel({ status: 'completed', verified: true })).toEqual({ text: 'Completed · verified', tone: 'ok' });
    expect(statusLabel({ status: 'completed', verified: false }).text).toBe('Completed · not verified');
    expect(statusLabel({ status: 'terminated', verified: false }).text).toBe('Stopped (no reply)');
  });
  it('only unfinished, not-live tasks can be continued', () => {
    expect(canResume({ status: 'terminated' }, new Set(), 'a')).toBe(true);
    expect(canResume({ status: 'completed' }, new Set(), 'a')).toBe(false);
    expect(canResume({ status: 'running' }, new Set(['a']), 'a')).toBe(false);
    expect(canResume({ status: 'resumed' }, new Set(), 'a')).toBe(false);
  });
  it('formats provenance and time', () => {
    expect(provenanceLabel('agent_summary')).toBe('agent summary (unverified)');
    const now = new Date('2026-12-06T10:00:00Z');
    expect(formatWhen('2026-12-06T09:30:00Z', now)).toBe('30 min ago');
    expect(formatWhen('2026-12-06T07:00:00', now)).toBe('3 h ago');
    expect(formatWhen('2026-12-01T07:00:00Z', now)).toBe('2026-12-01 07:00');
  });
});
