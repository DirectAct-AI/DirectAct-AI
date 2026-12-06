# Direct Act — Security Implementation Plan & Status (2026-12-06)

Dependency order: L1 identity → L2 browser isolation → L3 network → L4/L5 agent & approvals → L6 data/files →
L7 app/frontend → L8 supply chain → L9 monitoring.

| Pri | Finding | Layer | Change | Files | Migration | Tests | Rollback | Status |
|---|---|---|---|---|---|---|---|---|
| P0 | SEC-01 shared Chrome | L2 | per-(user,profile) dirs/keys, legacy adoption | browser_session.py, chrome_profiles.py, chrome.py | dirs moved only for single owner (non-destructive) | test_browser_session (2 new), real Chrome | revert commit; legacy dirs untouched when ambiguous | DONE ✔ |
| P1 | SEC-02 LAN/metadata | L3 | network_policy.py, policy/agent/executor/redirect/containment | network_policy.py, action_policy.py, actions.py, agent.py | none | test_security (net), 2 real-Chrome | revert | DONE ✔ |
| P1 | SEC-03 markdown images | L7 | no images, safe URLs, CSP img-src | Markdown.jsx, vite.config.js | none | markdown.test.js | revert | DONE ✔ |
| P1 | SEC-04 approval replay | L5 | single-use approvals | agent.py | none | real-Chrome test | revert | DONE ✔ |
| P1 | SEC-05 token in URL + CSWSH | L1/L7 | subprotocol auth, Origin check | websocket.py, websocket_manager.py, socket.js | old clients still work | test_security WS | revert | DONE ✔ |
| P1 | SEC-06 rate limits | L1 | in-process limiter | rate_limit.py, auth.py, websocket.py | none | 3 tests | revert | DONE ✔ |
| P2 | SEC-07 parser DoS | L6 | async+timeout, caps, perms | documents.py, actions.py | none | test + real Chrome | revert | DONE ✔ |
| P2 | SEC-08 deps | L8 | PyJWT, protobuf, ggai, npm fixes | requirements.txt, package*.json | `pip install -r`, `npm install` | pip-audit 0, npm audit 0, full suites | pin back | DONE ✔ |
| P2 | SEC-09 headers/CSP | L7 | middleware + build CSP | security_headers.py, main.py, vite.config.js, index.html, theme-init.js | none | header test, e2e under CSP | remove middleware | DONE ✔ |
| P2 | SEC-11 prompt fencing | L4 | untrusted blocks | agent.py, memory_context.py | none | real-Chrome test | revert | DONE ✔ |
| P2 | SEC-13 payload caps | L7 | frame/message limits | websocket.py | none | test | revert | DONE ✔ |
| P2 | SEC-16 revocation | L1 | token_version + /auth/logout | models.py, database.py, auth_utils.py, auth.py, frontend auth | additive ALTER TABLE (default 0) | 2 tests | column is ignored if code reverted | DONE ✔ |
| P3 | SEC-12/14/15/20 | L1/L7/L9 | generic errors, 127.0.0.1, password ≥8, redacted action log | websocket.py, config.py, auth.py, orchestrator.py | none | tests / bandit | revert | DONE ✔ |
| P3 | SEC-17/18 | L2/L3 | superseded by SEC-23 / SEC-22 (milestone 2) | — | — | — | — | DONE ✔ (see below) |
| P3 | SEC-19 | L8 | superseded by SEC-25 (milestone 2) | — | — | — | — | DONE ✔ (see below) |

## Milestone 2 — final hardening (implemented 2026-12-06)
| Phase | Findings | Change | Files | Migration | Rollback | Status |
|---|---|---|---|---|---|---|
| A agent authorization | SEC-26, 27, 33, 34, 36, 37 | no approval cache, exact parameters, task-scope checks, host:port network scope, secret masking, memory trust + fencing | agent.py, memory_service.py, memory_context.py | none | revert | FIXED AND VERIFIED (SEC-27 partial) |
| B network boundary | SEC-21, 22, 35, 38 | DNS-pinning egress proxy, CDP document loading, IP classification rewrite, allowlist API + UI | egress_proxy.py, network_policy.py, actions.py, chrome.py, chrome_profiles.py, NetworkAccessCard.jsx | none (allowlist starts empty) | `BROWSER_EGRESS_PROXY=false` | FIXED AND VERIFIED (pipe mode) |
| C Chrome transport | SEC-23, 30 (Chrome), 32 | pipe transport by default, explicit arg list, quotas, no port/path in API | browser_session.py, config.py | none; `BROWSER_CDP_TRANSPORT=tcp` restores old mode | env switch | IMPLEMENTED BUT NOT FULLY VERIFIED (Windows) |
| D sessions | SEC-24, 28, 29, 31, 39 | opaque cookie sessions, CSRF, backoff, password policy, WS revalidation, JWT removal | auth_utils.py, auth.py, password_policy.py, websocket.py, websocket_manager.py, models.py, api.js, auth.js, socket.js, SettingsPage.jsx, AuthPage.jsx, requirements.txt | new table `auth_sessions` (create_all); everyone signs in again once; old JWTs refused, legacy localStorage key deleted | revert commit (users sign in again) | FIXED AND VERIFIED |
| E production serving | SEC-25, 30 (storage, conversations) | backend serves dist, start.ps1 build + `-Dev`, no source maps, quotas | spa.py, main.py, start.ps1, vite.config.js, README.md, sessions.py, actions.py | `npm run build` (start.ps1 does it) | `SERVE_FRONTEND=false` + `start.ps1 -Dev` | FIXED AND VERIFIED (start.ps1 NOT RUN) |
| F tests + docs | all | adversarial, proxy, pipe, SPA, session tests; docs | tests/*, .directact/security/* | — | — | done |

## Next (recommended, not implemented)
1. Run `start.ps1` and the backend suite on the Windows PC (pipe transport, ACLs) — the only untested platform.
2. Periodically run tests/test_adversarial_real.py with the real model planner instead of the scripted one.
3. WebRTC fixture test for the proxied-UDP-only switch.
4. CI job: pip-audit, npm audit, bandit and the security test files on every push.
