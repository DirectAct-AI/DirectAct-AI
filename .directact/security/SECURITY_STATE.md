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
