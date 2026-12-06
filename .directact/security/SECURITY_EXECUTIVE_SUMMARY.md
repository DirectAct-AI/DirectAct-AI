# Direct Act — Security Executive Summary (2026-12-06)

**Posture before:** solid foundations (ownership checks on every API, HITL bound to task/session/user with the
120 s rule, deterministic action policy, no password/cookie handling, per-user memory), but one critical design flaw
and several high-impact gaps typical of AI browser agents.

**Most serious findings (all fixed and verified by tests):**
1. **Critical — accounts shared one Chrome**: a second Direct Act account could use the first account's signed-in
   Chrome window. Now every account gets its own Chrome data folder and connection.
2. **High — the agent could be pushed into your local network or cloud metadata** by a malicious page, link, redirect
   or PDF. Metadata/link-local addresses are now always refused; private-network addresses need your approval unless
   you named them.
3. **High — model output could leak data through images**; images are no longer loaded and a strict CSP applies.
4. **High — one approval could cover a repeated purchase/send**; approvals are now single-use.
5. Token in WebSocket URLs, no brute-force limits, unbounded document parsing, vulnerable dependencies, missing
   security headers — all fixed.

**Verification:** 157 backend tests on real Chrome, 15 frontend tests, browser end-to-end and 10-viewport
regression, pip-audit 0, npm audit 0, bandit clean, secret scan clean.

**Remaining exposure (accepted, documented):** prompt injection cannot be eliminated (the deterministic policy limits
its impact), Chrome's loopback debugging port is unauthenticated by design, DNS rebinding, JWT in localStorage,
the UI still runs on the Vite dev server. See SECURITY_RESIDUAL_RISKS.md.

**Recommended next steps:** serve the built UI from the backend and move the token to an HttpOnly cookie; add a CI
job for the security checks; consider a network-level request guard in Playwright.

## Update — final hardening (2026-12-06)
The five known residual risks were addressed: the browser is now controlled through a private pipe (no debugging
port); all of Chrome's traffic passes a DNS-pinning egress proxy, so local-network and cloud-metadata addresses are
blocked at the connection itself (DNS rebinding included); sign-in uses an HttpOnly cookie with CSRF protection and
WebSockets are re-checked on every message; the backend serves the production build instead of the Vite dev server;
and every consequential step asks again with its exact parameters. Five further defects found by the new tests were
fixed. Prompt injection remains only partly mitigated (live-model testing NOT RUN), and Windows was not tested.
Details: FINAL_SECURITY_HARDENING_REPORT.md.
