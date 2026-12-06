# Direct Act — Security Test Report (2026-12-06)

## Environments
- Cloud test container: Python 3.13, Google Chrome (real browser for Playwright tests), Playwright 1.44.
- Device VM: Python 3.10, Node 22.23.5 (frontend build/tests); no Chrome (real-browser tests skip there).

## Commands and results
| Check | Command | Result |
|---|---|---|
| Backend full suite (real Chrome) | `pytest -q tests/` | **157 passed, 1 skipped** (120 s realtime test, env-gated) |
| Backend suite (VM, no Chrome) | `pytest -q tests/` | 138 passed, 20 skipped (real-Chrome tests) |
| New security tests | `tests/test_security.py` | 35 cases passed (network policy 24, JWT forgery 5 variants, logout revocation, lockout, registration limit, headers, WS subprotocol/Origin, size limits, parser timeout) |
| Browser isolation | `test_browser_session.py` (+2) | passed |
| Real-Chrome security | approval single-use, prompt fencing, LAN containment, metadata redirect | passed |
| Frontend unit | `npx vitest run` (vitest 5.1.2) | **15 passed** (incl. 3 markdown-safety tests) |
| Frontend lint | `npx oxlint src` | 0 warnings, 0 errors |
| Frontend build | `npx vite build` | OK, CSP meta injected |
| Python deps | `pip-audit -r requirements.txt` | before: 10 advisories in python-jose, protobuf, ecdsa · **after: none** |
| JS deps | `npm audit` | before: 11 packages (3 critical incl. dev) · **after: 0** |
| SAST | `bandit -r app -ll` | before: B104 (0.0.0.0) · **after: clean** |
| Secrets | regex scan of working tree + full `git log -p` (Google/OpenAI/GitHub keys, private keys) | 0 hits; backend/.env git-ignored |
| E2E regression (real Chrome, built SPA + backend, CSP active) | flows.py | signup, HITL approve/deny, 120 s-rule timeout (shortened window), history, documents (PDF preview), browser page, settings, deep links — **all passed, 0 console errors** |
| Responsive regression | responsive.py (10 viewports × 6 pages) | no overflow; mobile HITL at 320/390/768 OK |

## Before/after evidence for confirmed issues
- SEC-01: new isolation test fails on the old keying (one launch, shared connection) and passes now (two dirs, two launches).
- SEC-02: `classify_url` cases and the real-Chrome redirect test (302 → 169.254.169.254) are refused; previously
  `read_document` followed up to 5 redirects with no host checks.
- SEC-04: two "Send" clicks now produce two confirmation requests (previously one).
- SEC-05: `ws.accepted_subprotocol == "directact.v1"`; foreign Origin → close 4003.
- SEC-06: 9th bad login → 429; 11th registration/hour → 429.

## Limitations
- No physical-device or Windows-host run in this session (the user's PC is the target platform; Chrome/Windows
  specifics such as ACLs on profile dirs were not exercised).
- No live LLM: planner behaviour under real prompt-injection attempts was simulated with scripted planners.
- Dynamic scanning (ZAP etc.) and fuzzing were not run.
