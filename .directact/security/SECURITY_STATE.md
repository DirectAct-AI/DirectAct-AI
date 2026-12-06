# Security Hardening — State (2026-12-06)
- Phases 1–11 done: inspection, research (OWASP LLM Top 10 2025/2026, OWASP SSRF cheat sheet, Chrome 136
  remote-debugging change, python-jose advisories), threat model, findings SEC-01…SEC-20, implementation, tests, docs.
- Completed fixes: SEC-01–09, 11–16 (revocation part), 20. Accepted: SEC-10, 17, 18. Partial: SEC-16 (storage), SEC-19.
- Exact next task: serve `frontend/dist` from FastAPI and switch start.ps1 to it (SEC-19), then HttpOnly-cookie auth.
- Users must reinstall deps after pulling: `pip install -r backend/requirements.txt` (PyJWT replaces python-jose;
  google-generativeai 0.8.5; protobuf 5.29.6) and `npm install` in frontend/ (start.ps1 does the npm part).
