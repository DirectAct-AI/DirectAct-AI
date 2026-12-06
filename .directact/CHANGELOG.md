# DirectAct-AI — Changelog

## 2026-12-05 — Session 1
- Phase 0: created .directact/ memory files and full pre-change backup zip.
- Phase 1 (VERIFIED): removed desktop automation end-to-end (6 backend services, desktop tests, rego policies, desktop
  commands/guard checks/router branch/prompts/UI/deps/config), removed fake REST chat stub and desktop-only approval path,
  replaced stale docs with a browser-only README. Tests: compileall, 35-module import, TestClient WS smoke, frontend build — all passed.
- Phase 2 (core): task_lifecycle.py + hitl_manager.py + intervention events; 15 unit/real-time tests passed, full 120 s real test passed (120.18 s).
- Phase 2 (VERIFIED, backend): integrated HITL into orchestrator (confirmation interventions) and WebSocket (background
  task jobs, intervention_response, cancel_task, reconnect re-delivery, refusal of new tasks while one is active).
  Added tests/test_ws_hitl_integration.py. Full suite: 20 passed, 1 skipped; full 120 s real-time test passed.
  Test venv packages: fastapi==0.141.1 uvicorn[standard]==0.52.4 python-dotenv pydantic==2.12.5 pydantic-settings==2.15.0
  sqlalchemy==2.0.30 aiosqlite==0.20.0 httpx==0.28.1 python-multipart python-jose[cryptography]==3.3.0 passlib[bcrypt]==1.7.4
  bcrypt==4.1.3 email-validator psutil pytest pytest-asyncio google-generativeai==0.7.2 openai==2.16.0 playwright==1.44.0 keyring.
- Remaining issues: UI for interventions/voice (Phase 6); browser lifecycle + profiles (Phase 3); dynamic agent (Phase 4).

## 2026-12-05 — Session 2
- Phase 3 (VERIFIED): Chrome profile discovery (metadata only) + per-user authorization, Persistent Browser Session
  Manager (managed profile dir per profile, detached real Chrome over CDP, never closes/kills, reconnect, explicit close),
  web_engine cut to a Playwright page adapter + generic loop (−1,350 lines incl. hardcoded handlers), browser errors ⇒ HITL
  Retry/Cancel, authenticated /chrome + /browser routes, extension + live bridge + session_manager + app/mcp deleted,
  ProfileSelector rewritten. Tests: 35 passed incl. real-Chrome persistence test (cloud), 34 passed on device VM, frontend build OK.
- Phases 4+5 (VERIFIED): inspector, typed actions + executor, security action policy, BrowserAgent with verification/recovery/HITL; Gemini stream fix; javascript: URL bypass fixed. Tests 74 passed (real Chrome) / 65 passed (VM).
- Phase 6 (VERIFIED): intervention card (text+voice, countdown, options, voice reply), voice manager, WS outbox +
  reconnect fix, task bar with Stop, Browser tab with live viewport, fake HITL toggle removed; vitest 7 passed; UI e2e passed.
- Phase 7 (VERIFIED): removed vault_service/action_cache/stale scripts; JWT secret auto-generated (0600) instead of public
  default; SECRET_KEY removed; sqlalchemy 2.0.43; start.ps1 checks Chrome (no bundled Chromium); README rewritten;
  .gitignore excludes .directact/backup + tmp; flaky SQLite-lock test harness fixed. Final: 77 passed (cloud, real Chrome),
  68 passed (VM), frontend tests/build OK.

## 2026-12-05 — Universal Agent Extension started
- Created UNIVERSAL_MEMORY_SPEC.md, UNIVERSAL_AGENT_EXTENSION_PLAN.md, UNIVERSAL_AGENT_EXTENSION_STATE.md.
- U1: persistent user-isolated memory (BrowserTask/TaskEvent/MemoryRecord/ArtifactReference, FTS5 search, redaction, hooks, /api/v1/memory routes); tests green.
- U2: memory-grounded recall answers (no fabrication; ambiguity → ask), continue-previous-task from checkpoint with live-page re-check; tests green.
- U3: document/PDF reading with page references, downloads as artifacts (executables refused), artifact memory.
- U4: ads/sponsored never clicked (Skip-ad allowed), consent/dialog awareness, unexpected-change detection, verified CAPTCHA hand-off, password-manager-assisted sign-in.
- U5: History tab (search, detail timeline, continue, delete, delete-all), resume_task_id over WebSocket, README memory section. Backend 117 passed/1 skipped (real Chrome); frontend tsc/vitest/build OK; UI e2e OK.

## 2026-12-06 — Frontend transformation started
- Audit done; FRONTEND_DESIGN_SYSTEM.md, FRONTEND_TRANSFORMATION_PLAN.md, FRONTEND_TRANSFORMATION_STATE.md created.

## 2026-12-06 — Frontend transformation (F1–F13 VERIFIED)
- Rebuilt frontend as React + JavaScript/JSX + Tailwind 4 + Motion with the Direct Act brand (ember/ink, trace motif,
  chevron-cursor mark), new shell, workspace, HITL card, live trace, history, documents, browser, settings.
- Backend: GET /memory/artifacts and /memory/artifacts/{id}; greeting/system prompt renamed to Direct Act.
- start.ps1 reinstalls frontend deps when package.json changes. Tests: see FRONTEND_TRANSFORMATION_STATE.md.

## 2026-12-06 — Security audit & hardening
- Findings SEC-01…SEC-20 in .directact/security/. Fixed: cross-account Chrome sharing (critical), LAN/metadata navigation & document redirects, markdown image exfiltration, reusable approvals, JWT in WS URL (+Origin check), rate limits, parser DoS & download caps, dependency CVEs (PyJWT, protobuf, npm), security headers/CSP, prompt fencing, payload caps, token revocation, password policy, redacted action log.
- Verified: backend 157 passed (real Chrome), frontend 15 passed, e2e + responsive regression, pip-audit/npm audit 0, bandit clean.

## 2026-12-06 — Final security hardening (SEC-21…SEC-39)
- Chrome controlled over `--remote-debugging-pipe` by default (no TCP debugging port); explicit Chrome argument list;
  Chrome quotas; CDP port/paths removed from the API.
- DNS-pinning egress proxy for the automation Chrome: metadata/link-local/reserved never reachable; private addresses
  need a task-scoped host:port grant or the saved allowlist (new Browser → Private network access card, API
  `GET/PUT /api/v1/browser/network-allowlist`). Documents load inside Chrome via CDP (`loadNetworkResource`).
- IP classification rewrite (special-purpose ranges BLOCK, IPv4-mapped/6to4/Teredo handled); host:port-scoped agent checks.
- Agent: no approval caching, exact parameters in approval prompts, data-egress and download-intent checks, secret
  values never echoed; memory trust metadata and fenced recall.
- Auth: opaque server-side sessions in HttpOnly SameSite=Strict cookies, CSRF (HMAC + Origin + Fetch-Metadata),
  idle/absolute expiry, sign out / sign out everywhere, WebSocket per-message revalidation and close on logout,
  `?token=` refused, JWT/PyJWT removed, legacy localStorage token purged; passwords ≥15 chars + blocklist; progressive
  login backoff; case-insensitive e-mail; registration limits and `ALLOW_REGISTRATION`; storage and conversation quotas.
- Production serving: backend serves `frontend/dist` (cache rules, headers, no source maps); start.ps1 builds first,
  `-Dev` for Vite; README updated.
- Tests: real-Chrome suite 227 passed / 1 skipped; VM 193 passed / 35 skipped; frontend 15 passed; e2e 11/11;
  pip-audit / npm audit / bandit clean. NOT RUN: Windows host, live AI model, HTTPS.
