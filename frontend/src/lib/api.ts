import axios from 'axios';
import type { Session, Message, HealthResponse, ActionLog } from '../types';

const TOKEN_KEY = 'directact_token';

const api = axios.create({
  baseURL: '/api/v1',
  headers: { 'Content-Type': 'application/json' },
  timeout: 30000,
});

// FIX: Auto-attach JWT token to every request so authenticated endpoints work.
// Previously the general API (sessions, chat, actions) had no token, causing
// 401 errors for all calls after login.
api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// ---- Health ----
export async function fetchHealth(): Promise<HealthResponse> {
  const res = await api.get<HealthResponse>('/health/detailed');
  return res.data;
}

// ---- Sessions ----
export async function fetchSessions(): Promise<Session[]> {
  const res = await api.get<Session[]>('/sessions');
  return res.data;
}

export async function createSession(name = 'New Session'): Promise<Session> {
  const res = await api.post<Session>('/sessions', { name });
  return res.data;
}

export async function deleteSession(id: string): Promise<void> {
  await api.delete(`/sessions/${id}`);
}

// ---- Chat (history; live messages use the WebSocket) ----
export async function fetchMessages(sessionId: string): Promise<Message[]> {
  const res = await api.get<Message[]>(`/chat/${sessionId}/messages`);
  return res.data;
}

// ---- Actions ----
export async function fetchActions(sessionId: string): Promise<ActionLog[]> {
  const res = await api.get<ActionLog[]>(`/actions/${sessionId}`);
  return res.data;
}

export async function fetchPendingApprovals(sessionId: string): Promise<ActionLog[]> {
  const res = await api.get<ActionLog[]>(`/actions/pending/${sessionId}`);
  return res.data;
}

export default api;
