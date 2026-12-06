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
| P3 | SEC-17/18 | L2/L3 | residual (documented) | — | — | — | — | ACCEPTED |
| P3 | SEC-19 | L8 | serve built SPA from backend (recommended) | start.ps1 | — | — | — | NEXT |

## Next (not yet implemented)
1. Serve `frontend/dist` from FastAPI (single origin, headers applied) and make start.ps1 build once (SEC-19).
2. Move the JWT to an HttpOnly SameSite=Strict cookie + CSRF header once the SPA is same-origin (SEC-16 residual).
3. Optional: Playwright `context.route` guard that aborts any request to metadata/link-local addresses (network-level
   backstop for SEC-18), measured for performance first.
4. CI job running pip-audit, npm audit, bandit and the security test files on every push.
