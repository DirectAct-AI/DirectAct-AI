import { create } from 'zustand';
import { authApi, errorMessage, getToken, setToken } from '../lib/api.js';

export const useAuth = create((set, get) => ({
  user: null,
  token: getToken(),
  status: getToken() ? 'checking' : 'anonymous', // checking | authenticated | anonymous
  error: null,

  async check() {
    if (!get().token) { set({ status: 'anonymous' }); return; }
    set({ status: 'checking' });
    try {
      const user = await authApi.me();
      set({ user, status: 'authenticated', error: null });
    } catch (err) {
      if (err?.response?.status === 401 || err?.response?.status === 403) {
        setToken(null);
        set({ user: null, token: null, status: 'anonymous' });
      } else {
        // Server unreachable: keep the token, show the error; the user can retry.
        set({ status: 'anonymous', error: errorMessage(err) });
      }
    }
  },

  async login(email, password) {
    set({ error: null });
    try {
      const res = await authApi.login({ email, password });
      setToken(res.token);
      set({ token: res.token, user: res.user, status: 'authenticated' });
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
      setToken(res.token);
      set({ token: res.token, user: res.user, status: 'authenticated' });
      return true;
    } catch (err) {
      set({ error: errorMessage(err, 'Could not create the account.') });
      return false;
    }
  },

  logout({ server = false } = {}) {
    const token = getToken();
    if (server && token) authApi.logout(token).catch(() => {});   // revoke issued tokens
    setToken(null);
    set({ user: null, token: null, status: 'anonymous', error: null });
  },

  clearError() { set({ error: null }); },
}));
