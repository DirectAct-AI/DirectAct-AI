# Chrome Profile Fix — Report (2026-12-06)

## Problem
Direct Act opened a Chrome window that was signed out of everything (it looked like Guest or a brand-new
profile) instead of the Chrome profile the person actually uses.

## Root cause (verified in code and on this PC)
1. **Profile selection was metadata only.** `chrome_profiles.discover_profiles()` lists the person's real
   profiles from `Local State`, and authorizing one only stored its *id*. `browser_session.PersistentBrowserSessionManager._open()`
   then launched Chrome with `--user-data-dir=<~/.directact-ai>/chrome-profiles-v2/<account>/<profile>` — a **new,
   empty folder**. On this PC that folder exists as `chrome-profiles-v2/u-…/profile-7` while the real profiles live in
   `%LOCALAPPDATA%\Google\Chrome\User Data`. A new user-data folder has no sign-ins, cookies or history, so every site
   looked logged out. That is the "Guest" behaviour the person saw.
2. **Why it was built that way.** Since Chrome 136, `--remote-debugging-port/pipe` is ignored for Chrome's *default*
   data folder (https://developer.chrome.com/blog/remote-debugging-port). The earlier phases worked around that by
   always using a separate folder — and the UI never made it clear that this was a different, empty profile.
3. **Silent fresh context.** In the TCP attach paths, `browser.contexts[0] if browser.contexts else await browser.new_context()`
   would silently create an incognito-like empty context if Chrome exposed none.
4. **No path to the running Chrome.** Nothing could attach to the Chrome the person already had open (PID 1892 on this
   PC, Chrome 158, launched normally with no debugging), and there was no supported consent step.

Not causes (checked): executable detection (finds `C:\Program Files\Google\Chrome\Application\chrome.exe`), Windows
User Data path, `Local State` parsing, profile ordering, no `--guest`/`--incognito` flags anywhere, lock handling
(already reported `PROFILE_IN_USE` and never killed Chrome).

## Fix — explicit connection modes
| Mode | Name in code | Purpose |
|---|---|---|
| `existing` (default) | CONNECT_TO_AUTHORIZED_EXISTING_CHROME | Attach to the person's own running Chrome, in the authorized profile, with its existing sign-ins. |
| `managed` (opt-in) | LAUNCH_USER_AUTHORIZED_PERSISTENT_PROFILE | Previous behaviour: separate Direct Act Chrome folder per account+profile. Chosen explicitly on the Browser page with a warning that it is a separate, signed-out profile. |
| `test_isolated` | TEST_ISOLATED_BROWSER | Throw-away profile for automated tests only; refused unless `BROWSER_ALLOW_TEST_ISOLATED=true`. |

Nothing falls back from one mode to another. Failures raise a `BrowserSessionError` that the orchestrator turns into
the existing Human-in-the-Loop Retry/Cancel question (same 120-second rule, voice + text).

### How `existing` mode connects (supported, consent-based — Chrome 144+)
1. One-time, in the person's Chrome: open `chrome://inspect/#remote-debugging` and turn on
   "Allow remote debugging for this browser instance" (https://developer.chrome.com/blog/chrome-devtools-mcp-debug-your-browser-session).
   Chrome then writes `DevToolsActivePort` (port + `/devtools/browser/<id>`) into its User Data folder.
2. Direct Act reads that file, checks the port with a plain TCP connect (no handshake), and verifies with `psutil` that
   the listener is **loopback-only**, the executable is **chrome.exe**, and it runs as **the same OS user**. Otherwise:
   `ENDPOINT_UNTRUSTED`.
3. It connects with Playwright `connect_over_cdp(ws://127.0.0.1:<port>/devtools/browser/<id>)` (Playwright upgraded
   1.44 → 1.65.3; ≥1.60 is needed for Chrome's consent endpoint). **Chrome shows its own Allow dialog**; the person
   clicks Allow. Timeout 90 s (`BROWSER_EXISTING_CONNECT_TIMEOUT_S`), then `CONSENT_NOT_GRANTED`.
4. It identifies which profile Chrome's new tabs open in by reading the "Profile Path" line of `chrome://version` in a
   background tab (closed immediately). Must equal the authorized profile and live in the real User Data folder,
   otherwise `PROFILE_NOT_OPEN` (fallback when unreadable: `Local State` must list exactly that one open profile).
5. It uses `browser.contexts[0]` (the real profile). It never calls `new_context()`.
6. The agent works only in tabs it opens itself. `tabs_for_page()` / `list_tabs()` hide the person's own tabs and other
   profiles' windows from the agent (planner prompt, tab count, `switch_tab`).
7. "Disconnect" (and app shutdown) only drops the CDP connection. Direct Act never sends `Browser.close` to the
   person's Chrome and never kills it.

Never done: debugging flags on the default folder (guarded by `assert_not_default_user_data_dir`), copying profile
databases, reading/exporting cookies or passwords, bypassing locks, killing Chrome, Chrome extensions, desktop automation.

### Multi-account isolation
- The person's own Chrome belongs to the OS user, so only **one Direct Act account** may drive it at a time. Ownership is
  persisted in `~/.directact-ai/authorizations.json` (`existing_chrome_owner`). A second account gets
  `PROFILE_CONFLICT` (also after restarts) until the owner disconnects, revokes, or switches to managed mode.
- Managed mode keeps the per-account folders from SEC F-01 unchanged.

### Connection status record
`~/.directact-ai/connection-status/<account-hash>.json`: session id, connection type, state, authorization state,
profile directory, user-data directory, Chrome PID, executable, version, endpoint-owner check, connected time.
No cookies, passwords or tokens. The API (`/browser/status`) exposes mode, version, session id and tab count only —
no ports or paths (SEC-32 kept).

## Files changed
- `backend/app/services/browser_session.py` — modes, existing-Chrome discovery/verification/connect, profile identity,
  ownership, tab scoping, no fresh contexts, Chrome 136 guard, status record.
- `backend/app/services/chrome_profiles.py` — per-user connection mode, existing-Chrome ownership, `running_profiles()`.
- `backend/app/api/routes/chrome.py` — `GET/PUT /browser/mode`, mode + readiness in `/chrome/profiles`, revoke releases ownership.
- `backend/app/services/orchestrator.py` — new error codes routed to the HITL profile question.
- `backend/app/services/browser/agent.py`, `browser/actions.py` — agent sees only its own tabs in the person's Chrome.
- `backend/app/core/config.py`, `backend/.env.example` — `BROWSER_DEFAULT_MODE`, `BROWSER_EXISTING_CONNECT_TIMEOUT_S`, `BROWSER_ALLOW_TEST_ISOLATED`.
- `backend/requirements.txt` — `playwright==1.65.3`.
- `frontend/src/features/browser/BrowserPage.jsx`, `store/browser.js`, `lib/api.js` — "Which Chrome Direct Act uses"
  choice, the one-time Chrome step, Disconnect (instead of Quit) for your own Chrome, 120 s connect timeout.
- Tests: new `tests/test_browser_existing_chrome.py` (15 unit), `tests/test_existing_chrome_real.py` (4 real Chrome);
  existing managed-mode tests now pass `default_mode="managed"`; real-Chrome tests made Windows-safe (`os.geteuid`).

## Tests performed (actual results on this Windows PC, Chrome 158.0.8127.108)
| Acceptance test | How | Result |
|---|---|---|
| 1 Existing Chrome detection | Real Chrome started on its own test folder with a DevTools endpoint; Direct Act attaches, verifies pid/exe/owner (`verified`), identifies profile `Default` via chrome://version, creates no folder | PASS |
| 2 Actual user session | That Chrome signed in to a local test site by itself; Direct Act's tab opens the site and shows "Signed in as alice" with no login | PASS |
| 3 Guest fallback prevention | No endpoint → `EXISTING_DEBUGGING_DISABLED` with chrome://inspect instructions; no new chrome.exe process, no folder; HITL Retry/Cancel path (orchestrator) | PASS |
| 4 Multiple profiles / accounts | Authorized `Profile 1` while Chrome runs `Default` → `PROFILE_NOT_OPEN`; switch needs authorization; second account → `PROFILE_CONFLICT` (also after restart) | PASS |
| 5 Restart and reconnection | Disconnect + detach (Direct Act restart); Chrome PID unchanged; new manager reconnects to the same PID; still signed in | PASS |
| 6 Profile lock | Real Chrome holds the managed folder without automation → `PROFILE_IN_USE`, Chrome left running | PASS |
| 7 Security regression | Full backend suite (see SECURITY_STATE.md for numbers); pipe-mode "no debugging port", egress proxy, single-use approvals, adversarial tests all pass | PASS |
| 8 Environment security | See ENVIRONMENT_SECURITY_REPORT.md | PASS |
| UI | Browser page rendered from the production build at 1280 px and 390 px (no horizontal scroll); frontend tests 15/15, oxlint 0 errors | PASS |

**Not verified (needs the person):** the live connection to the person's everyday Chrome. On this PC remote debugging is
currently off (no `DevToolsActivePort` in User Data), and turning it on and clicking Chrome's Allow dialog are the
person's own security decisions. The test above uses the identical endpoint mechanism, minus that dialog.

## User actions required
1. `pip install -r backend/requirements.txt` (Playwright 1.65.3 — already installed on this PC).
2. In your everyday Chrome open `chrome://inspect/#remote-debugging`, turn on "Allow remote debugging for this browser instance".
3. In Direct Act → Browser: keep "Your own Chrome", authorize the profile you use (Chrome's last-used profile here is
   `Profile 18`), press Connect Chrome, click **Allow** in Chrome.
4. If several Chrome profile windows are open, new tabs go to one of them; if it is not the authorized one Direct Act
   says so — close the other profile's windows or authorize that profile.

## Remaining compatibility limitations
- Needs Chrome 144+ (installed: 158). Older Chrome: use the managed mode.
- In `existing` mode Chrome's traffic does not go through Direct Act's egress proxy (it cannot be added to a running
  Chrome); the agent-level URL/network policy still applies. Managed mode keeps the proxy. Recorded in SECURITY_STATE.md.
- While remote debugging is enabled in Chrome, other local programs of the same OS user could also request a
  connection; Chrome asks for Allow each time, so only approve requests you started.
- Chrome shows "Chrome is being controlled by automated test software" while connected.
- Exact next task if continuing: run steps 2–3 above with the person, then run a real browser task on a signed-in site
  and record the result here.

## Follow-up (2026-12-06, after the person's first test)
- **Separate about:blank window in the person's test:** their backend (started 9:52 PM by start.ps1) was still the
  pre-fix process, so it ran the old managed-mode code. Restart it to load the fix.
- **"The AI produced an unusable step":** Gemini answered 404 for `gemini-2.5-flash` (retired for this key), so the
  planner had no valid action. The model is now a setting, `GEMINI_MODEL` (default `gemini-3.5-flash-lite`, fallback
  `gemini-flash-lite-latest`). Verified live with the person's key: three planner calls returned valid actions.
- **Run in the existing window, reuse the empty tab:** in `existing` mode Direct Act now reuses an empty tab
  (New Tab / about:blank) of the authorized profile, in the person's current window, and brings it to the front. Only
  if there is none does it open ONE new tab in that same window (never a new window). Tabs with content are never
  touched or shown to the agent.
- Test `test_four_tab_window_reuses_the_empty_tab_and_leaves_others_alone` (real Chrome): window with 3 content tabs +
  1 New Tab → Direct Act uses exactly the New Tab, still 4 tabs in 1 window, the other 3 unchanged, signed-in site
  works; a second chat opens one tab in the same window. PASS.
- Live check of the person's own Chrome (no connection made, so no Allow dialog): remote debugging is now ON, the
  endpoint is loopback, owned by chrome.exe PID 1892 of this Windows user, and the open profile is `Profile 18`
  (TeamWorkSpace), which matches the profile their Direct Act account authorized.
- Full backend suite: 247 passed, 1 skipped, 0 failed.
- Next step for the person: restart Direct Act (`.\start.ps1 -Dev`), run a task, click Allow in Chrome.
