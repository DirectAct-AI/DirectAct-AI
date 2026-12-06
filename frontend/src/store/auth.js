import { create } from 'zustand';
import { authApi, errorMessage, setCsrfToken } from '../lib/api.js';

/** Session state. The session itself lives in an HttpOnly cookie the page cannot read. */
export const useAuth = create((set) => ({
  user: null,
  status: 'checking', // checking | authenticated | anonymous
  error: null,

  async check() {
    set({ status: 'checking' });
    try {
      const res = await authApi.session();
      setCsrfToken(res.csrf_token);
      set({ user: res.user, status: 'authenticated', error: null });
    } catch (err) {
      setCsrfToken(null);
      const code = err?.response?.status;
      set({ user: null, status: 'anonymous', error: code === 401 || code === 403 ? null : errorMessage(err) });
    }
  },

  async login(email, password) {
    set({ error: null });
    try {
      const res = await authApi.login({ email, password });
      setCsrfToken(res.csrf_token);
      set({ user: res.user, status: 'authenticated' });
      return true;
    } catch (err) {
      set({ error: errorMessage(err, 'Sign-in failed. Check your email and password.') });
      return false;
    }
  },

  async register(name, email, password) {
    set({ error: null });
    try {
      const res = await authApi.register({ name, email, password });
      setCsrfToken(res.csrf_token);
      set({ user: res.user, status: 'authenticated' });
      return true;
    } catch (err) {
      set({ error: errorMessage(err, 'Could not create the account.') });
      return false;
    }
  },

  /** server: end the session on the server; everywhere: end every session of this account. */
  async logout({ server = false, everywhere = false } = {}) {
    if (server) {
      try { await (everywhere ? authApi.logoutAll() : authApi.logout()); } catch { /* already ended */ }
    }
    setCsrfToken(null);
    set({ user: null, status: 'anonymous', error: null });
  },

  clearError() { set({ error: null }); },
}));
