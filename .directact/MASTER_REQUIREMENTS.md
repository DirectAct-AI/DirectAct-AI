# DirectAct-AI — Master Requirements (compact, permanent reference)

Source: "Master Engineering Prompt — Browser-only transformation" + "Token-aware planning / checkpoint" prompt (user, 2026-12-05).
This file is the functional source of truth. Do not drop requirements.

## R1 Browser-only architecture / Desktop removal
- Delete (not hide) all desktop automation: services, engines, broker, app discovery, OS file commands, desktop endpoints, UI (Desktop toggle/sections), config, deps (pywin32, pywinauto, Pillow if unused), env vars, tests, docs.
- No mouse coordinates, keyboard simulation, screen recognition, OS-level automation.
- Keep shared utilities the browser path needs (refactor, don't blindly delete). No broken imports.

## R2 Chrome profile discovery + authorized sessions
- Auto-detect Chrome profiles (name, folder, email metadata from Preferences), show in UI, user selects.
- Isolated context per profile, persistent sessions, multiple profiles, persistent agent<->browser connection.
- Only Playwright / persistent contexts / CDP. NO Chrome extension required (remove existing one).
- NEVER: extract/decrypt cookies, export passwords/tokens, read credential DBs, expose keys, bypass OS/profile security,
  kill Chrome, circumvent profile locks, auto-bypass CAPTCHA/auth.
- Handle: Chrome running / not running / profile in use / lock conflict / remote debugging unavailable / connection failure.
  Tell the user and ask for authorization or safe restart. Never silently kill/replace Chrome.
- CONSTRAINT (verified 2026-12-05): Chrome >=136 ignores --remote-debugging-port/pipe on the DEFAULT user-data-dir.
  => Design: DirectAct-managed Chrome user-data-dir per selected profile (user signs in once; session persists).

## R3 Persistent browser lifecycle
- Chrome stays open after task completion / failure / timeout. Keep window, tabs, state, auth, profile, context.
- Central Persistent Browser Session Manager: init, connect, persist, page/tab mgmt, state sync, reconnect, graceful shutdown.
- Never call browser.close()/context.close()/page.close() at end of a task. Don't recreate session per task.
- Task lifecycle separate from browser lifecycle. Close only on explicit user request / authorized shutdown.
- Consecutive tasks reuse the session (YouTube → Google → other site).

## R4 Generic AI dynamic browser automation
- NL instruction → objective → inspect browser → dynamic plan → actions → observe → verify → adapt → report.
- Inspection: DOM, accessibility tree, semantic info, text, links, inputs, buttons, forms, attributes.
- Reusable primitives: navigate, click, type, fill, select, scroll, read, inspect, switch tab, new tab, wait, capture state, verify.
- Recovery on failure; ask the user (HITL) instead of guessing.
- NO hardcoding of tasks/sites/selectors/sequences (remove existing site-specific handlers).

## R5 Global Human-in-the-Loop (shared mechanism for every subsystem)
- Triggers (non-exhaustive): not understood, insufficient info, ambiguous plan, site inaccessible, browser connection failure,
  profile inaccessible, session unavailable, unexpected page, element not found, action unverifiable, auth required, 2FA,
  CAPTCHA, site permission prompt, browser security warning, extra authorization needed, invalid LLM action,
  unexpected tool error, no next step determinable, any unsafe/unreliable continuation.
- Flow: Detect → Pause (no dependent actions) → Explain (what/where/why/what needed) → Communicate (text + voice)
  → Wait ≤120 s → Resume from checkpoint after validating response → Timeout ⇒ terminate task safely.

## R6 Voice + text
- Every intervention message shown as text AND spoken (browser SpeechSynthesis; no external keys).
- User can answer by text, or voice where supported (browser SpeechRecognition). Both feed the same HITL handler.
- Response bound to the correct pending task/intervention. Voice → validated text before resuming.
- Graceful handling of missing mic/audio permissions; voice failure never blocks text. Use app language when possible.

## R7 Strict 120-second timeout
- Central Human Intervention Manager, server-side timer with cancellation.
- States: IDLE, RUNNING, NEEDS_USER_INPUT, WAITING_FOR_USER, RESUMING, COMPLETED, FAILED, TERMINATED, CANCELLED.
- Deadline starts at intervention creation; unique task_id + intervention_id; accept only matching text/voice replies;
  reject duplicate/stale replies; cancel timer on valid reply; resume from checkpoint; terminate at 120 s;
  heartbeats/system messages never reset; unrelated user messages never resolve it; works while frontend disconnected.
- Timeout message: "Task terminated because no user response was received within 120 seconds."
- Timeout terminates ONLY the task executor — never closes Chrome/window/context/tabs/session.

## R8 Safe execution & approval
- Auto: open sites, read, search, navigate, play requested video, inspect, explicitly requested low-impact interactions.
- Confirm first: send email/message, purchase, payment, publish, delete important data, legal/financial form submit,
  sensitive account settings, other irreversible/high-impact. A general instruction ≠ blanket permission.
- Respect origin/permission boundaries, protect session info, never fabricate permission or success.

## R9 Architecture (clear interfaces, single source of truth)
1 Chrome Profile Discovery 2 Browser Authorization 3 Persistent Browser Session Manager 4 Browser Inspection Engine
5 AI Task Planner 6 Dynamic Action Executor 7 Task Verification 8 Recovery/Error Manager 9 HITL Manager
10 Voice Communication Manager (frontend) 11 Timeout & Task Lifecycle Manager 12 Security & Authorization Manager.
Single source of truth for: task state, browser session, checkpoint, pending intervention, deadline, completion.
No duplicate task managers/timers/browser sessions/error systems.

## R10 Testing (must actually run; never claim unexecuted tests passed)
T1 desktop removal + builds; T2 profile discovery/selection/lock handling; T3 authorized session reuse (no cookie extraction);
T4 persistent browser across tasks; T5 dynamic tasks; T6 HITL scenarios; T7 text comms; T8 voice comms + fallback;
T9 120 s timeout — deterministic mock-clock tests + one real-time integration test; browser stays open after timeout.

## R11 Quality
Typed interfaces, logging, task-state tracking, no placeholders/fake success/TODO-only code, no leaks/dangling connections,
clean shutdown, unit + integration tests, updated docs/setup.

## Process (checkpoint prompt)
- `.directact/` = persistent memory: this file, IMPLEMENTATION_PLAN.md, IMPLEMENTATION_STATE.md, CHANGELOG.md.
- Statuses: NOT_STARTED, IN_PROGRESS, BLOCKED, COMPLETED, VERIFIED. Distinguish Implemented / Integrated / Verified.
- Each new session: read these 4 files → verify targeted source state → resume at "Exact next action". Don't redo work.
- Checkpoint after every major subtask; final SESSION CHECKPOINT report at end of session.
