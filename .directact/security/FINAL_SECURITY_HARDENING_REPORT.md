# Direct Act — Final Security Hardening Report (2026-12-06)

Starting point: commit 141324e (security audit SEC-01…SEC-20). This milestone closes the five known residual risks
as far as the architecture allows, re-audits the earlier controls, and adds adversarial tests. Nothing was pushed.
No claim is made that the system cannot be attacked; the remaining risks are listed in SECURITY_RESIDUAL_RISKS.md.

## Status of the five known residual risks
| # | Risk | What changed | Status |
|---|---|---|---|
| 1 | Advanced prompt injection | Deterministic, model-independent checks: no approval caching (each consequential step asks, showing exact text/address/option); data-egress check for unnamed hosts with large URL payloads; downloads need file intent; host:port-scoped network authorization; secrets never echoed; memory carries code-derived trust and recalled page text is fenced. 8 adversarial real-Chrome fixtures with a planner that obeys the injection | PARTIALLY MITIGATED (deterministic layers FIXED AND VERIFIED; live-model resistance NOT RUN) |
| 2 | Chrome CDP local debugging | Default transport is a process-bound pipe (`--remote-debugging-pipe`): no TCP port, no DevToolsActivePort. Chrome sandbox untouched; Playwright's automation defaults not used; an existing Chrome is never killed (PROFILE_IN_USE instead). No CDP password exists and none is claimed. TCP mode stays opt-in | IMPLEMENTED BUT NOT FULLY VERIFIED (verified on Linux with real Chrome; Windows NOT RUN) |
| 3 | DNS rebinding / SSRF | Enforcement moved to the network connection: a DNS-pinning egress proxy that every Chrome request passes through (sub-resources, iframes, fetch, redirects, documents). All DNS answers are validated, the connection goes to the validated address, metadata/link-local/reserved are never reachable, private addresses need a task-scoped host:port grant or the user's saved allowlist (Browser → Private network access) | FIXED AND VERIFIED in default pipe mode (rebinding mock resolver + real Chrome); PARTIALLY MITIGATED in opt-in TCP mode |
| 4 | Token in browser storage | Server-side opaque sessions in an HttpOnly SameSite=Strict cookie (`__Host-` + Secure over HTTPS); only a hash is stored; idle 24 h / absolute 7 d; HMAC CSRF token + Origin + Fetch-Metadata checks; login CSRF check; token never given to browsers; WebSocket authenticated by cookie (browser Origin required) or by subprotocol for non-browser clients, never by URL; session re-checked on every message; logout / logout-all close live sockets; JWT code and PyJWT removed; old localStorage token deleted | FIXED AND VERIFIED (HTTPS variant not exercised) |
| 5 | Vite dev server | FastAPI serves `frontend/dist` with SPA fallback, cache rules, security headers/CSP, no source maps, traversal/dotfile protection; start.ps1 builds and runs only the backend (`-Dev` for Vite); README updated; `vite preview` not used | FIXED AND VERIFIED (start.ps1 itself NOT RUN on Windows) |

## Re-audit of earlier controls (summary)
Approval binding (now per-execution, parameter-bound; HITL replies bound to user/session/task/intervention, single
use, expiring), lockout (replaced by progressive backoff), enumeration (identical errors/timing; sign-up duplicate
message accepted), password guidance (NIST SP 800-63B-4, ≥15), registration abuse (limits, quotas, switch), secret
logging (no secrets logged; model-proposed secrets no longer echoed), PDF/download limits (unchanged + per-user
storage quota), dependencies (pip-audit 0, npm audit 0). Details: SECURITY_AUDIT_REPORT.md.

## New findings during this milestone
SEC-35 special-purpose IP ranges were approvable · SEC-36 host-level instead of host:port authorization · SEC-37 secret
values echoed in prompts/history · SEC-38 `loadNetworkResource` redirects are invisible to CDP `Fetch` (TCP mode gets a
cookie-less pre-flight) · SEC-39 case-sensitive e-mails. All fixed except SEC-38 (PARTIALLY MITIGATED, TCP mode only).

## Verification
Real-Chrome backend suite 227 passed / 1 skipped; VM suite 193 passed / 35 skipped; frontend 15 tests, lint clean,
build without source maps; end-to-end against the backend-served build 11/11; pip-audit, npm audit, bandit, secret
scan clean. NOT RUN: Windows host, live AI model, HTTPS, WebRTC fixture. Full table: SECURITY_TEST_REPORT.md.

## What users notice
- Open the app at http://127.0.0.1:8000 (start.ps1 builds the UI first). Everyone signs in again once.
- New passwords need at least 15 characters (a few unrelated words work well).
- Repeated wrong passwords cause a short, growing pause instead of a 15-minute lock.
- Settings has "Sign out" and "Sign out everywhere".
- Private-network addresses (router, NAS) are blocked unless named in the request, approved during the task, or
  listed under Browser → Private network access.
- In the default mode the Chrome window Direct Act started closes when the backend stops (it still stays open after
  tasks, timeouts and cancellations).
