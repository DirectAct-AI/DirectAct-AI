import { describe, expect, it } from 'vitest';
import { applyStepEvent, canResume, interventionMeta, memoryStatus, taskPhase } from '../taskModel.js';

describe('taskModel', () => {
  it('derives the headline only from real state and steps', () => {
    expect(taskPhase({ state: 'running', steps: [] }).label).toBe('Understanding your request');
    const steps = applyStepEvent([], { type: 'task_step_started', step_index: 1, command_type: 'read_document', description: 'read document' });
    expect(taskPhase({ state: 'running', steps }).label).toBe('Reading the document');
    const done = applyStepEvent(steps, { type: 'task_step_completed', step_index: 1, success: true, output_summary: 'Read PDF' });
    expect(done[1].status).toBe('done');
    expect(taskPhase({ state: 'running', steps: done }).label).toBe('Deciding the next step');
    expect(taskPhase({ state: 'waiting_for_user' }).tone).toBe('wait');
    expect(taskPhase({ state: 'terminated' }).label).toMatch(/no reply/);
  });
  it('maps intervention kinds to what the user must do', () => {
    expect(interventionMeta('confirmation').group).toBe('confirm');
    expect(interventionMeta('captcha').group).toBe('captcha');
    expect(interventionMeta('two_factor').group).toBe('auth');
    expect(interventionMeta('element_not_found').group).toBe('stuck');
  });
  it('labels memory honestly and gates resume', () => {
    expect(memoryStatus({ status: 'completed', verified: false }).text).toBe('Completed · not verified');
    expect(canResume({ id: 'a', status: 'terminated' })).toBe(true);
    expect(canResume({ id: 'a', status: 'completed' })).toBe(false);
    expect(canResume({ id: 'a', status: 'running' }, new Set(['a']))).toBe(false);
  });
});
