import { create } from 'zustand';
import { browserApi, errorMessage } from '../lib/api.js';

/** Chrome profile + persistent session status (real /chrome and /browser endpoints). */
export const useBrowser = create((set, get) => ({
  profiles: [],
  activeProfileId: null,
  userDataDir: '',
  status: null,            // { connected, profile_id, tabs, connection_mode, ... }
  connectionMode: 'existing', // 'existing' = your own running Chrome; 'managed' = separate Direct Act profile
  existingChrome: null,    // { debugging_enabled, open_profiles, last_used_profile, owner_is_other_account }
  loaded: false,
  error: null,
  busy: false,

  async refresh() {
    try {
      const [p, s] = await Promise.all([browserApi.profiles(), browserApi.status()]);
      set({
        profiles: p.profiles, activeProfileId: p.active_profile, userDataDir: p.chrome_user_data_dir, status: s,
        connectionMode: p.connection_mode || 'existing', existingChrome: p.existing_chrome || null, loaded: true, error: null,
      });
    } catch (err) {
      set({ loaded: true, error: errorMessage(err, 'Could not read Chrome profiles.') });
    }
  },

  async run(fn) {
    set({ busy: true, error: null });
    try {
      await fn();
      await get().refresh();
      return true;
    } catch (err) {
      set({ error: errorMessage(err) });
      await get().refresh().catch(() => {});
      return false;
    } finally {
      set({ busy: false });
    }
  },

  activeProfile() {
    const { profiles } = get();
    return profiles.find((p) => p.active) ?? null;
  },
}));
