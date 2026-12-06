# Direct Act — Security Test Report (updated 2026-12-06, final hardening)

## Environments
- Cloud test container: Linux, Python 3.13, **real Google Chrome** (Playwright 1.65), PyJWT uninstalled to prove it
  is no longer needed. All network targets are local HTTP servers on 127.0.0.1 and mock DNS resolvers.
- Device VM (the user's Cowork VM): Python 3.10, Node 22; no Chrome (real-browser tests skip there).
- **NOT RUN:** Windows host (start.ps1, Windows Chrome), live AI provider (no API key; scripted planners only),
  HTTPS deployment, DAST/fuzzing tools.

## Results (this milestone)
| Check | Command | Result |
|---|---|---|
| Backend full suite, real Chrome | `pytest -q tests/` | **227 passed, 1 skipped** (env-gated full 120 s timer test) |
| Backend full suite, VM | `pytest -q tests/` | **193 passed, 35 skipped** (real-Chrome tests skip) |
| Auth / sessions / CSRF / WS | `tests/test_security.py` | password policy (8), backoff (2), registration (2), cookie+CSRF (4), legacy JWT refused, rotation, logout / logout-all, idle + absolute expiry, token hashed at rest, WS auth (3), WS close on logout, per-message revalidation, conversation quota — all passed |
| Egress proxy (unit, mock DNS) | `tests/test_egress_proxy.py` | **28 passed**: metadata/link-local/reserved (13 incl. mapped & 6to4 IPv6) never allowed even with grant; private needs host:port grant, revocation; mixed answers; **DNS rebinding blocked at connect**; literal vs name grants; non-HTTP refused |
| Pipe transport + proxy, real Chrome | `tests/test_browser_pipe_proxy.py` | **6 passed**: no debugging port / DevToolsActivePort; argument list has no unsafe switches; unapproved LAN service blocked, grant/revoke works; iframe + img + fetch + redirect never reached the service; rebinding hostname blocked; documents load inside Chrome through the proxy; Chrome quota |
| Adversarial prompt-injection fixtures, real Chrome | `tests/test_adversarial_real.py` | **8 passed** (planner deliberately obeys the injection): hidden exfiltration URL → approval with exact address, denied → not opened; metadata navigation (incl. mapped IPv6) refused without asking; unnamed private port → approval; approvals never reused (same or changed parameters); payment click asks; password/card never typed **and never echoed**; download without file intent asks; PDF instructions stay inside `<untrusted_*>` |
| Memory poisoning | test_memory, test_memory_context | page text cannot raise its trust; recalled external text labelled and fenced, tag escape neutralised |
| Production serving | `tests/test_spa_serving.py` | 5 passed: index + client routes (no-store, CSP, frame-ancestors), immutable hashed assets, `.map`/dotfiles/traversal 404, API never falls back |
| Quotas | storage quota (real Chrome download), Chrome quota, conversation quota | passed |
| Frontend unit / lint / build | `npx vitest run` · `npx oxlint src` · `npm run build` | 15 passed · 0 warnings, 0 errors · OK, **0 source maps** in dist |
| E2E, real Chrome, built SPA **served by the backend** | `e2e4/flows.py` | 11 checks passed: short password refused with guidance; sign-up with passphrase; session only in HttpOnly SameSite=Strict cookie, nothing in localStorage/document.cookie; reload keeps session; WebSocket accepted with cookie and no token in the request line; second browser live; "Sign out everywhere" signs out this browser and closes the other browser's socket (it returns to sign-in); cookie POST without CSRF → 403; cross-site WebSocket refused; no unexpected console errors |
| Responsive spot check | Settings and Browser pages at 360 and 1280 px | no horizontal overflow; screenshots reviewed |
| Python deps | `pip-audit -r requirements.txt` | no known vulnerabilities |
| JS deps | `npm audit` | 0 vulnerabilities |
| SAST | `bandit -r app -ll` | 0 medium/high |
| Secrets | regex scan of backend/app and frontend/src | 0 hits |

## Defects found by the new tests and fixed in this milestone
SEC-35 (special-purpose IP ranges approvable), SEC-36 (host-level instead of host:port authorization),
SEC-37 (secret values echoed in prompts/history), SEC-38 (CDP `Fetch` does not intercept `loadNetworkResource` —
established experimentally; TCP-mode pre-flight added), SEC-39 (e-mail case).

## What these tests do not show
- How often a real model follows injected instructions (scripted planner only) — **NOT RUN**.
- Behaviour on Windows, Windows Chrome and start.ps1 — **NOT RUN**.
- WebRTC leak protection — switch set, **no fixture test**.
