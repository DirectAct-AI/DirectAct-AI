import axios from 'axios';

const TOKEN_KEY = 'directact_token';
const api = axios.create({ baseURL: '/api/v1/memory', timeout: 30000 });
api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

export interface MemoryTask {
  id: string;
  session_id: string;
  instruction: string;
  status: string;
  outcome_summary: string | null;
  verified: boolean;
  final_url: string | null;
  sites: string[];
  checkpoint: Record<string, unknown>;
  error: string | null;
  resumed_from: string | null;
  created_at: string | null;
  updated_at: string | null;
  completed_at: string | null;
}

export interface MemoryEvent {
  id: string;
  kind: string;
  summary: string;
  url: string | null;
  data: Record<string, unknown>;
  created_at: string;
}

export interface MemoryArtifact {
  id: string;
  kind: string;
  filename: string;
  source_url: string | null;
  size: number | null;
  page_count: number | null;
  available: boolean;
  created_at: string;
}

export interface MemoryTaskDetail {
  task: MemoryTask;
  events: MemoryEvent[];
  artifacts: MemoryArtifact[];
}

export interface MemorySearchHit {
  kind: 'task' | 'memory';
  id: string;
  title: string;
  snippet: string;
  category: string;
  provenance: string;
  status: string | null;
  source_url: string | null;
  task_id: string | null;
  created_at: string;
}

export async function listMemoryTasks(limit = 100): Promise<MemoryTask[]> {
  return (await api.get<{ tasks: MemoryTask[] }>('/tasks', { params: { limit } })).data.tasks;
}
export async function getMemoryTask(id: string): Promise<MemoryTaskDetail> {
  return (await api.get<MemoryTaskDetail>(`/tasks/${id}`)).data;
}
export async function deleteMemoryTask(id: string): Promise<void> {
  await api.delete(`/tasks/${id}`);
}
export async function deleteAllMemory(): Promise<number> {
  return (await api.delete<{ deleted_tasks: number }>('', { params: { confirm: true } })).data.deleted_tasks;
}
export async function searchMemory(q: string, limit = 20): Promise<MemorySearchHit[]> {
  return (await api.get<{ results: MemorySearchHit[] }>('/search', { params: { q, limit } })).data.results;
}
export async function downloadArtifact(a: MemoryArtifact): Promise<void> {
  const res = await api.get(`/artifacts/${a.id}/file`, { responseType: 'blob' });
  const url = URL.createObjectURL(res.data as Blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = a.filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

// ── pure helpers (unit-tested) ────────────────────────────────────────────────
export const RESUMABLE_STATUSES = new Set(['terminated', 'failed', 'cancelled', 'waiting', 'running']);

export function canResume(task: Pick<MemoryTask, 'status'>, liveTaskIds: Set<string>, id: string): boolean {
  return RESUMABLE_STATUSES.has(task.status) && !liveTaskIds.has(id);
}

export function statusLabel(task: Pick<MemoryTask, 'status' | 'verified'>): { text: string; tone: 'ok' | 'warn' | 'bad' | 'info' } {
  switch (task.status) {
    case 'completed':
      return task.verified ? { text: 'Completed · verified', tone: 'ok' } : { text: 'Completed · not verified', tone: 'warn' };
    case 'terminated': return { text: 'Stopped (no reply)', tone: 'bad' };
    case 'failed': return { text: 'Failed', tone: 'bad' };
    case 'cancelled': return { text: 'Cancelled', tone: 'warn' };
    case 'waiting': return { text: 'Waiting for you', tone: 'info' };
    case 'running': return { text: 'Running', tone: 'info' };
    case 'resumed': return { text: 'Continued later', tone: 'info' };
    default: return { text: task.status, tone: 'info' };
  }
}

export function provenanceLabel(p: string): string {
  return ({ verified: 'verified result', observed: 'seen on page', user_provided: 'you told me',
            agent_summary: 'agent summary (unverified)' } as Record<string, string>)[p] ?? p;
}

export const EVENT_LABELS: Record<string, string> = {
  requested: 'Requested', executed: 'Did', verified: 'Verified', failed: 'Problem', extracted: 'Found',
  intervention: 'Asked you', user_response: 'You replied', user_decision: 'Your decision', checkpoint: 'Checkpoint',
  outcome: 'Outcome', resumed: 'Continued', artifact: 'File', navigation: 'Opened', planned: 'Planned',
};

export function formatWhen(iso: string | null, now: Date = new Date()): string {
  if (!iso) return '';
  const d = new Date(iso.endsWith('Z') || iso.includes('+') ? iso : iso + 'Z');
  const mins = Math.round((now.getTime() - d.getTime()) / 60000);
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins} min ago`;
  const hrs = Math.round(mins / 60);
  if (hrs < 24) return `${hrs} h ago`;
  return d.toISOString().slice(0, 16).replace('T', ' ');
}
