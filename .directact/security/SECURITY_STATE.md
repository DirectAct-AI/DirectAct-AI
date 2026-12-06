# Security Hardening — State (2026-12-06, final hardening milestone)
- Milestone 1 (commit 141324e): SEC-01…SEC-20.
- Milestone 2 (this work): SEC-21…SEC-39 implemented and tested; docs updated (FINDINGS, AUDIT_REPORT, THREAT_MODEL,
  IMPLEMENTATION_PLAN, TEST_REPORT, RESIDUAL_RISKS, INCIDENT_RESPONSE, FINAL_SECURITY_HARDENING_REPORT).
- Test status: real-Chrome suite 227 passed / 1 skipped; VM suite 193 passed / 35 skipped; frontend 15 passed, lint
  clean, build OK; e2e 11/11; pip-audit / npm audit / bandit clean.
- NOT RUN: Windows host, live AI model, HTTPS deployment, WebRTC fixture.
- After pulling: `pip install -r backend/requirements.txt`, run `start.ps1` (it builds the frontend; the app is then
  at http://127.0.0.1:8000). Everyone signs in again once (old tokens are retired). New passwords need 15+ chars.
- Exact next task: run `start.ps1` and `pytest -q` on the Windows PC and record the result in SECURITY_TEST_REPORT.md.
- Nothing has been pushed; the user pushes with `git push origin main` from their own terminal.

# Chrome profile fix + environment protection (2026-12-06, after commit 7eab490)
- Root cause of the "Guest"/signed-out Chrome: authorized profiles were launched in a NEW empty Direct Act folder
  (`~/.directact-ai/chrome-profiles-v2/...`), never the real profile. Details: ../CHROME_PROFILE_FIX_REPORT.md.
- New default mode `existing`: attach to the user's own Chrome via Chrome 144+ consent-based remote debugging
  (chrome://inspect/#remote-debugging + Chrome's Allow dialog). Endpoint must be loopback-only, chrome.exe, same OS
  user. No flags on the default folder, no cookie/password access, never closes or kills Chrome, no silent fallback.
- Kept: SEC F-01 per-account folders (managed mode), pipe transport + egress proxy (managed mode), single-use
  approvals, network policy, no ports/paths in API responses. New: one Direct Act account owns the user's Chrome at a
  time (PROFILE_CONFLICT), agent sees only the tabs it opened.
- New residual risk: in `existing` mode Chrome traffic is not behind the egress proxy (agent-level URL policy still
  applies); while Chrome's remote debugging toggle is on, other local programs can request a connection (Chrome asks
  Allow each time).
- Env: .env files never committed; .gitignore hardened; key fragments removed from logs (one-way fingerprint).
  ../ENVIRONMENT_SECURITY_REPORT.md. ACTION: rotate the Gemini keys (they were pasted in a chat).
- Tests (Windows, Chrome 158): backend 245 passed / 1 skipped / 1 failed — the failure is
  test_recall_answers_only_from_memory, which calls live Gemini and fails because `gemini-2.5-flash` is retired for
  this key (same failure before this change). Before this change: 192 passed, 2 failed, 33 errors (Windows-only
  `os.geteuid` in test helpers, now fixed). New: 15 unit + 4 real-Chrome tests for existing mode, all pass.
  Frontend: 15/15 tests, oxlint 0 errors, build OK.
- Exact next task: with the person, enable chrome://inspect/#remote-debugging in their Chrome, authorize their
  profile, Connect + Allow, run one task on a signed-in site, record it in CHROME_PROFILE_FIX_REPORT.md. Then update
  the Gemini model name in llm_service.py.
- Follow-up: empty-tab reuse in the existing window + GEMINI_MODEL setting; suite 247 passed / 1 skipped / 0 failed.
- Nothing pushed.
