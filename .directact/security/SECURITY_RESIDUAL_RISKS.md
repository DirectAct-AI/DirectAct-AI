# Direct Act — Residual Risks (2026-12-06)

| ID | Risk | Why it remains | Current mitigation | Recommendation |
|---|---|---|---|---|
| R-1 | Prompt injection can still mislead the planner (wrong page, wrong data in answers) | No known complete defence for LLMs | Untrusted fencing; deterministic CONFIRM/USER_ONLY/DENY for consequential actions; single-use approvals; network policy; HITL | Keep consequential categories broad; consider a second "action critic" model; log and review denials |
| R-2 | Consequential buttons with innocuous labels ("Continue") may not be classified as consequential | Policy keys on element text | Payment/credential fields are USER_ONLY; checkout URLs flagged | Add form/page-context signals (payment forms, order totals) |
| R-3 | Unauthenticated CDP on loopback (SEC-17) | Chrome design | Separate user-data dir (Chrome ≥136 rule), random port, 0700 dirs, per-user isolation | Consider `--remote-debugging-pipe`; keep OS account single-user |
| R-4 | DNS rebinding between check and Chrome's resolution (SEC-18) | Browser resolves independently | Post-navigation containment for clicks; metadata hosts blocked by name and IP | Playwright `context.route` backstop for link-local IPs |
| R-5 | JWT in localStorage | Requires same-origin cookie migration | CSP, no raw HTML, no remote images, revocation via sign-out | HttpOnly cookie once SPA is served by backend |
| R-6 | Voice approvals | Speech recognition can mishear | Only exact option words are accepted; transcript shown; free text must be sent manually | Consider requiring a tap for "Approve" on purchases/payments |
| R-7 | Vite dev server used to run the UI | start.ps1 convenience | Upgraded, loopback only | Serve built SPA from backend |
| R-8 | Registration open to any local process | Local app design | Rate limit; per-user isolation of everything | Optional `ALLOW_REGISTRATION=false` after first account |
| R-9 | Duplicate-e-mail message on sign-up | Usability | Rate-limited | Acceptable for a local app |
| R-10 | Memory poisoning (remembered page text) | Pages are remembered by design | Provenance labels, untrusted fencing, user can delete | Periodic retention (Settings) |
