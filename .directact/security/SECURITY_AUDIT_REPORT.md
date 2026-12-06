# Direct Act — Security Audit Report (final hardening, 2026-12-06)

Scope: the whole repository at HEAD 141324e plus this milestone's changes (backend, frontend, start.ps1, dependency
manifests). Method: re-reading the code of every earlier control, threat modelling of the five known residual risks,
new attack-surface review, defensive adversarial tests against **local fixtures only**, dependency and static scans.
Nothing external was attacked. No system is claimed to be immune to attack.

## 1. Re-audit of earlier controls
| Control (earlier ID) | What was checked | Result |
|---|---|---|
| Per-user Chrome isolation (SEC-01) | keys/dirs per (user, profile), legacy adoption | holds; unchanged |
| Network policy (SEC-02) | IP classification | **gap found → SEC-35** (240/4, 0/8, benchmarking, documentation, 6to4/Teredo approvable); fixed |
| Markdown safety (SEC-03) | no images, safe links | holds |
| Approval binding (SEC-04) | replay, changed parameters, concurrency, expiry | approvals were cached by (label, URL) → **SEC-26**; HITL replies stay bound to intervention id + session + user + task, single use, 120 s server deadline (test_hitl_manager: stale/duplicate/foreign/expired). Replies are processed on one event loop, so two concurrent replies are serialised and only the first is accepted (duplicate test) |
| WebSocket auth (SEC-05) | URL token fallback, revalidation | `?token=` still accepted; no revalidation → SEC-24/31 |
| Rate limits / lockout (SEC-06/15) | lockout DoS, enumeration, guidance | hard lockout → SEC-28; 8-char minimum → SEC-29; e-mail case → SEC-39; login errors and timing identical for unknown e-mails (holds); duplicate-e-mail message on sign-up remains (rate-limited, accepted) |
| Registration abuse | quotas | none → SEC-30 |
| Parser/download limits (SEC-07) | PDF/doc size, time, downloads | holds (25 MB documents, 100 MB downloads, parse timeout, executables refused); per-user storage quota added (SEC-30) |
| Logging of secrets (SEC-20) | logger calls, action log, memory | no tokens/passwords/cookies logged; login log now records user id instead of e-mail; model-proposed secrets were echoed in prompts/history → **SEC-37** |
| Headers/CSP (SEC-09) | SPA, API, docs | holds; now applied to the backend-served SPA |
| Dependencies (SEC-08) | pip-audit, npm audit | 0 known vulnerabilities; PyJWT removed (no longer needed) |

## 2. The five known residual risks
| # | Risk | Outcome |
|---|---|---|
| 1 | Advanced prompt injection | Deterministic authorization strengthened (SEC-26/27/34/36/37), memory trust (SEC-33). 8 adversarial real-Chrome fixtures with a planner that deliberately obeys the injection. Live-model resistance: **NOT RUN** |
| 2 | CDP local debugging | Pipe transport by default (SEC-23); no CDP password exists and none is claimed; Chrome sandbox untouched; existing Chrome never killed |
| 3 | DNS rebinding / SSRF | Enforced at the network connection by a DNS-pinning proxy (SEC-22) — not only by URL pre-checks; tested with a rebinding mock resolver and real Chrome |
| 4 | Token in browser storage | HttpOnly cookie sessions + CSRF + WS revalidation; old tokens retired without fallback (SEC-24/31) |
| 5 | Vite dev server | Production build served by the backend (SEC-25); `vite preview` not used |

## 3. New attack surface reviewed
- Egress proxy itself: listens on 127.0.0.1 random port, no auth (any local process could use it as an HTTP proxy —
  it can only reach what the policy allows; documented R-12). Malformed requests, non-HTTP schemes refused; header size
  and connection count limited.
- Network-allowlist API: BLOCK-class and public entries refused, 50-entry cap, per user.
- SPA file serving: traversal, dotfiles, source maps (tests).
- Session table: only hashes stored; expiry; revocation.

## 4. Scans
pip-audit: 0 · npm audit: 0 · bandit (medium/high): 0 · secrets regex scan: 0 hits.

## 5. Not run (and why)
Windows host (start.ps1, Windows Chrome pipe/ACLs) — no Windows machine in this session. Live LLM provider — no
API key in the test environment; scripted planners were used and are labelled as such. HTTPS deployment
(`__Host-` cookie path) — local app served over http://127.0.0.1. DAST/fuzzing tools — not run.
