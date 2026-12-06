import { describe, expect, it } from 'vitest';
import { cleanAssistantText, formatBytes, hostOf, parsePages, relativeTime } from '../format.js';

describe('format', () => {
  it('splits page-tagged extraction', () => {
    expect(parsePages('[page 1] Intro\n[page 2] Notice: 60 days')).toEqual([{ n: 1, text: 'Intro' }, { n: 2, text: 'Notice: 60 days' }]);
    expect(parsePages('plain text')).toEqual([{ n: 1, text: 'plain text' }]);
    expect(parsePages('')).toEqual([]);
  });
  it('formats', () => {
    const now = new Date('2026-12-06T10:00:00Z');
    expect(relativeTime('2026-12-06T09:30:00', now)).toBe('30 min ago');
    expect(formatBytes(1536)).toBe('1.5 KB');
    expect(hostOf('https://www.example.com/x')).toBe('example.com');
    expect(cleanAssistantText('Hi ```action_plan\n{}\n```')).toBe('Hi');
  });
});
