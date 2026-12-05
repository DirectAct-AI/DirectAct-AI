# DirectAct-AI — Implementation Plan

Statuses: NOT_STARTED | IN_PROGRESS | BLOCKED | COMPLETED | VERIFIED
Environment notes: project is NOT a git repo (backup zip in .directact/backup/). Work happens through the device shell
(Linux VM mounting C:\Users\PC\Desktop\DirectAct-AI). Python 3.10 + Node 22 available there; Windows-only/Chrome runtime
behaviour (real Chrome profiles) must be verified by the user on Windows.

## Phase 0 — Project memory & roadmap — STATUS: COMPLETED
Objective: create .directact/ state files + pre-change backup.
Files: .directact/*. Test: files exist and are readable.

## Phase 1 — Desktop automation removal & browser-only cleanup — STATUS: VERIFIED (2026-12-05)
Objective: delete every desktop/OS-automation module and reference; app still imports/builds.
Tasks: delete os_engine.py, desktop_agent_broker.py, desktop_agent_client.py, app_discovery.py, platform_probe.py,
amsi_scanner.py, desktop_test.py, test_generalized.py; strip desktop/file commands from schemas/action_vocabulary.py;
strip file/dir/scan/sandbox checks from security_guard.py; remove DESKTOP from task_router.py, orchestrator.py, llm_service.py
prompts, websocket.py, chat.py, main.py lifespan; drop pywin32/pywinauto/Pillow from requirements; start.ps1 import check;
frontend: remove Desktop engine toggle, desktop copy, ViewportPanel desktop terminal, 'desktop' types, landing/about copy;
policies/*.rego (file-system policies, never evaluated) — delete.
Deps: none. Tests: python compileall + backend import smoke test (FastAPI app import, routes list); grep shows no desktop refs;
frontend `tsc -b && vite build`.

## Phase 2 — Task lifecycle state machine + Human Intervention Manager + 120 s timeout — STATUS: VERIFIED (backend, 2026-12-05) — UI part is Phase 6
Objective: single source of truth for task state/checkpoint/pending intervention/deadline (R5, R7, R9.9, R9.11).
New: backend/app/services/task_lifecycle.py (TaskState enum, TaskRecord, checkpoint store),
backend/app/services/hitl_manager.py (create intervention, await reply with injectable clock, validate task+intervention id,
reject stale/duplicate, timeout ⇒ TERMINATED, cancel), typed events (intervention_requested / resolved / timed_out,
task_state_changed) in schemas/events.py; WS message type `intervention_response`.
Deps: Phase 1. Tests: pytest unit tests with mock clock (T9 deterministic) + one real-time short-deadline async test
+ configurable 120 s real-time integration test.

## Phase 3 — Chrome profile discovery, authorization & Persistent Browser Session Manager — STATUS: VERIFIED (2026-12-05)
Objective: R2 + R3. Remove chrome-extension/, live_chrome_bridge.py, chrome_bridge route, debug routes.
New: services/chrome_profiles.py (discovery, metadata only), services/browser_session.py (per-profile managed user-data-dir
under ~/.directact/chrome-profiles/<slug>; launch real Chrome detached with --remote-debugging-port on 127.0.0.1 and
connect_over_cdp; reuse running instance; detect lock/in-use; never kill; reconnect; explicit close only),
authorization record (user must authorize a profile before use). Replace session_manager.py (unused) or refactor into it.
Routes: GET /chrome/profiles, POST /chrome/profiles/{id}/authorize, POST /browser/connect, POST /browser/close (explicit),
GET /browser/status — all JWT-protected. HITL used for lock/connection failures.
Tests: profile discovery with fixture dirs; lock detection; session manager with fake Playwright; real Chrome check on Windows by user.

## Phase 4 — Browser inspection, action primitives, AI planner/executor, verification, recovery — STATUS: VERIFIED (2026-12-05)
Objective: R4. Replace web_engine.py (≈2200 lines incl. hardcoded bus/YouTube handlers, browser-use dependency) with:
services/browser/inspector.py (DOM + accessibility snapshot with stable element refs), services/browser/actions.py (typed
primitives), services/agent/planner.py + executor loop (LLM JSON actions validated by Pydantic), verification + recovery;
all problems routed to HITL. Remove browser-use if unused.
Tests: unit tests with local HTML fixtures via Playwright (if browsers installable) + LLM mocked; invalid action ⇒ HITL.

## Phase 5 — Security & authorization manager — STATUS: VERIFIED (2026-12-05)
Objective: R8. Classify actions (low-impact vs consequential) from action type + element semantics + page context;
consequential ⇒ confirmation via HITL (same 120 s rule). Keep prompt-injection / blocked-domain guards from security_guard.
Tests: classification unit tests; confirmation flow tests.

## Phase 6 — Frontend: interventions, countdown, voice I/O, profile/session UI — STATUS: VERIFIED (2026-12-05)
Objective: R6 + UI for R2/R3/R5/R7. Intervention card with 120 s countdown (server deadline), text reply, voice reply
(SpeechRecognition), TTS (SpeechSynthesis) with fallback, profile selector + authorize + connect status, remove fake HITL toggle,
mount live viewport, fix WS reconnect-flag bug and dropped-message bug.
Tests: tsc/vite build; unit tests for voice manager fallback logic (vitest if added) ; manual checklist for user.

## Phase 7 — Integration, docs, cleanup, final verification — STATUS: VERIFIED (2026-12-05)
Objective: end-to-end tests (T1–T10), remove obsolete modules (vault_service, action_cache if unused, stale docs),
rewrite README/setup, start.ps1, .env.example. Final acceptance table.
