import { useEffect, useState } from 'react';
import api from '../../lib/api';

interface ChromeProfile {
  profile_id: string;
  display_name: string;
  email: string;
  authorized: boolean;
  active: boolean;
  managed_profile_dir: string;
}

interface ProfilesData {
  profiles: ChromeProfile[];
  active_profile: string | null;
  chrome_user_data_dir: string;
}

interface BrowserStatus {
  connected: boolean;
  profile_id: string | null;
  tabs: number;
}

const AVATAR_COLORS = [
  '#10b981', '#3b82f6', '#8b5cf6', '#ec4899',
  '#f59e0b', '#ef4444', '#06b6d4', '#84cc16',
];

function colorFor(id: string): string {
  let h = 0;
  for (const ch of id) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return AVATAR_COLORS[h % AVATAR_COLORS.length];
}

function errorText(err: unknown): string {
  const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (detail && typeof detail === 'object' && 'message' in detail) return String((detail as { message: unknown }).message);
  return 'Request failed';
}

/**
 * Chrome profile picker: lists detected profiles, lets the user explicitly
 * authorize one for the agent, switch the active profile, revoke access and
 * connect the persistent Chrome session.
 */
export function ProfileSelector() {
  const [data, setData] = useState<ProfilesData | null>(null);
  const [status, setStatus] = useState<BrowserStatus | null>(null);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const refresh = async () => {
    try {
      const [profiles, browser] = await Promise.all([
        api.get<ProfilesData>('/chrome/profiles'),
        api.get<BrowserStatus>('/browser/status'),
      ]);
      setData(profiles.data);
      setStatus(browser.data);
    } catch (err) {
      setMessage(errorText(err));
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setMessage(null);
    try {
      await fn();
      await refresh();
    } catch (err) {
      setMessage(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  const handleSelect = (profile: ChromeProfile) => {
    if (profile.authorized) {
      if (!profile.active) run(() => api.post(`/chrome/profiles/${encodeURIComponent(profile.profile_id)}/activate`));
      return;
    }
    const ok = window.confirm(
      `Authorize DirectAct to use the Chrome profile "${profile.display_name}"?\n\n` +
      'DirectAct opens a separate Chrome window with its own profile folder for this profile ' +
      '(Chrome does not allow automating your everyday profile folder). Sign in there once; ' +
      'DirectAct never reads or exports your cookies or passwords.',
    );
    if (ok) run(() => api.post(`/chrome/profiles/${encodeURIComponent(profile.profile_id)}/authorize`));
  };

  const handleRevoke = (profile: ChromeProfile) =>
    run(() => api.delete(`/chrome/profiles/${encodeURIComponent(profile.profile_id)}/authorize`));

  const handleConnect = () => run(() => api.post('/browser/connect'));

  const active = data?.profiles.find((p) => p.active) ?? null;
  const label = active?.display_name ?? 'No profile';

  return (
    <div className="profile-selector-wrap">
      <button
        className="profile-selector-trigger"
        onClick={() => setOpen(!open)}
        title={`Chrome profile: ${label}${status?.connected ? ' (connected)' : ''}`}
      >
        <div className="profile-avatar-mini" style={{ background: active ? colorFor(active.profile_id) : '#555' }}>
          {label.charAt(0).toUpperCase()}
        </div>
        <div className="profile-trigger-info">
          <span className="profile-trigger-name">{label}</span>
          <span className="profile-trigger-email">
            {status?.connected ? `Chrome connected · ${status.tabs} tab(s)` : active ? 'Chrome not connected' : 'Select & authorize'}
          </span>
        </div>
        <span className="profile-chevron">{open ? '▲' : '▼'}</span>
      </button>

      {open && (
        <div className="profile-dropdown">
          <div className="profile-dropdown-header">
            <span>🌐 Chrome Profiles</span>
            <span className="profile-count">{data?.profiles.length ?? 0} detected</span>
          </div>
          {message && <div className="profile-option-email" style={{ padding: '6px 12px', color: 'var(--error)' }}>{message}</div>}
          <div className="profile-dropdown-list">
            {data && data.profiles.length === 0 && (
              <div className="profile-option-email" style={{ padding: '8px 12px' }}>
                No Chrome profiles found in {data.chrome_user_data_dir}
              </div>
            )}
            {data?.profiles.map((profile) => (
              <div key={profile.profile_id} style={{ display: 'flex', alignItems: 'center' }}>
                <button
                  className={`profile-option ${profile.active ? 'active' : ''}`}
                  onClick={() => handleSelect(profile)}
                  disabled={busy}
                  style={{ flex: 1 }}
                >
                  <div className="profile-avatar-mini" style={{ background: colorFor(profile.profile_id) }}>
                    {profile.display_name.charAt(0).toUpperCase() || 'C'}
                  </div>
                  <div className="profile-option-info">
                    <span className="profile-option-name">{profile.display_name}</span>
                    <span className="profile-option-email">{profile.email || profile.profile_id}</span>
                  </div>
                  {profile.active ? (
                    <span className="profile-active-badge">Active</span>
                  ) : profile.authorized ? (
                    <span className="profile-active-badge" style={{ opacity: 0.6 }}>Authorized</span>
                  ) : (
                    <span className="profile-active-badge" style={{ opacity: 0.6 }}>Authorize</span>
                  )}
                </button>
                {profile.authorized && (
                  <button className="btn btn-ghost" disabled={busy} onClick={() => handleRevoke(profile)} title="Revoke authorization">
                    ✕
                  </button>
                )}
              </div>
            ))}
          </div>
          {active && (
            <div style={{ padding: 8 }}>
              <button className="btn" disabled={busy || status?.connected} onClick={handleConnect} style={{ width: '100%' }}>
                {status?.connected ? 'Chrome connected' : 'Open / connect Chrome'}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
