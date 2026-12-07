/**
 * Pure mapping from real backend task events to what the UI shows.
 * Nothing here invents progress: labels come from task_state_changed and
 * task_step_* events only.
 */

export const TERMINAL_STATES = new Set(['completed', 'failed', 'terminated', 'cancelled']);

const STEP_PHASE = {
  navigate: 'Navigating', new_tab: 'Opening a tab', switch_tab: 'Switching tabs', go_back: 'Going back',
  click: 'Acting on the page', type: 'Typing', select: 'Choosing an option', check: 'Setting an option',
  press: 'Pressing a key', scroll: 'Looking through the page', read: 'Reading the page',
  read_document: 'Reading the document', download: 'Downloading a file', wait: 'Waiting for the page',
  fill_form: 'Filling in the form', upload: 'Attaching a file', media: 'Controlling the video',
};

export function stepPhase(commandType) {
  return STEP_PHASE[commandType] ?? 'Working on the page';
}

/** Headline for a task from its latest real state + steps. */
export function taskPhase(task) {
  if (!task) return { label: 'Idle', tone: 'idle' };
  switch (task.state) {
    case 'needs_user_input':
    case 'waiting_for_user':
      return { label: 'Waiting for you', tone: 'wait' };
    case 'resuming':
      return { label: 'Resuming', tone: 'live' };
    case 'completed':
      return { label: 'Done', tone: 'ok' };
    case 'failed':
      return { label: 'Couldn’t finish', tone: 'bad' };
    case 'terminated':
      return { label: 'Stopped — no reply in time', tone: 'bad' };
    case 'cancelled':
      return { label: 'Cancelled', tone: 'muted' };
    case 'running': {
      const running = [...(task.steps || [])].reverse().find((s) => s && s.status === 'running');
      if (running) return { label: stepPhase(running.command_type), tone: 'live' };
      if (!task.steps?.length) return { label: 'Understanding your request', tone: 'live' };
      return { label: 'Deciding the next step', tone: 'live' };
    }
    default:
      return { label: 'Starting', tone: 'live' };
  }
}

export function isActive(task) {
  return !!task && !TERMINAL_STATES.has(task.state);
}

/** Intervention kind → what the user is being asked for. */
const KIND_META = {
  clarification: { group: 'question', label: 'Needs clarification' },
  missing_information: { group: 'question', label: 'Needs information' },
  confirmation: { group: 'confirm', label: 'Confirm before I act' },
  authentication: { group: 'auth', label: 'Sign-in needed' },
  two_factor: { group: 'auth', label: 'Verification code needed' },
  captcha: { group: 'captcha', label: 'Human check (CAPTCHA)' },
  site_permission: { group: 'permission', label: 'Site permission request' },
  security_warning: { group: 'security', label: 'Browser security warning' },
  browser_unavailable: { group: 'browser', label: 'Chrome needed' },
  profile_unavailable: { group: 'browser', label: 'Chrome profile needed' },
};

export function interventionMeta(kind) {
  return KIND_META[kind] ?? { group: 'stuck', label: 'I need your guidance' };
}

/** Memory task status → honest label. */
export function memoryStatus(task) {
  switch (task?.status) {
    case 'completed':
      return task.verified ? { text: 'Completed · verified', tone: 'ok' } : { text: 'Completed · not verified', tone: 'wait' };
    case 'terminated': return { text: 'Stopped (no reply)', tone: 'bad' };
    case 'failed': return { text: 'Failed', tone: 'bad' };
    case 'cancelled': return { text: 'Cancelled', tone: 'muted' };
    case 'waiting': return { text: 'Waiting for you', tone: 'wait' };
    case 'running': return { text: 'Running', tone: 'live' };
    case 'resumed': return { text: 'Continued later', tone: 'muted' };
    default: return { text: task?.status ?? 'Unknown', tone: 'muted' };
  }
}

export const RESUMABLE = new Set(['terminated', 'failed', 'cancelled', 'waiting', 'running']);

export function canResume(task, liveTaskIds = new Set()) {
  return !!task && RESUMABLE.has(task.status) && !liveTaskIds.has(task.id);
}

export function provenanceLabel(p) {
  return ({ verified: 'Verified result', observed: 'Seen on a page', user_provided: 'You told me',
    agent_summary: 'Agent summary · unverified' })[p] ?? p;
}

export const EVENT_LABELS = {
  requested: 'You asked', executed: 'Did', verified: 'Verified', failed: 'Problem', extracted: 'Found',
  intervention: 'Asked you', user_response: 'You replied', user_decision: 'You decided', checkpoint: 'Checkpoint',
  outcome: 'Outcome', resumed: 'Continued', artifact: 'File', navigation: 'Opened', planned: 'Planned',
};

/** Merge a step event into a task's step list (pure). */
export function applyStepEvent(steps = [], evt) {
  const next = steps.slice();
  const i = evt.step_index;
  const prev = next[i] ?? {};
  if (evt.type === 'task_step_started') {
    next[i] = { ...prev, index: i, command_type: evt.command_type, description: evt.description, status: 'running', started_at: evt.timestamp };
  } else {
    next[i] = {
      ...prev, index: i, command_type: evt.command_type ?? prev.command_type,
      description: prev.description ?? evt.output_summary, status: evt.success ? 'done' : 'failed',
      output: evt.output_summary, error: evt.error, duration_ms: evt.duration_ms, verified: evt.verified,
    };
  }
  return next;
}
