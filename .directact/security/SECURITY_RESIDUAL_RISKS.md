# Direct Act — Residual Risks (updated 2026-12-06, final hardening)

No system is immune to attack. These risks remain after this milestone, with the reason and the current mitigation.

| ID | Risk | Status | Why it remains | Mitigation now | Recommendation |
|---|---|---|---|---|---|
| R-1 | Prompt injection can still mislead the planner (wrong page, wrong answer, small data leaks through short URLs or known hosts, form text typed on the page the user asked for) | ACCEPTED RESIDUAL RISK | No complete defence for LLMs; live-model behaviour NOT RUN | Untrusted fencing (page, history, documents, memory); deterministic policy independent of the model; no approval caching; host:port network scope; egress proxy; data-egress and download-intent checks; HITL | Run the adversarial fixtures against the real model periodically; consider an action-critic model |
| R-2 | Consequential buttons with innocuous labels ("Continue") | PARTIALLY MITIGATED | Policy keys on element text and field types | Payment/credential fields USER_ONLY; checkout URLs flagged | Page-context signals (order totals, payment forms) |
| R-3 | Pipe-mode Chrome closes when the backend stops | ACCEPTED RESIDUAL RISK (usability) | Process-bound transport | Chrome still stays open after tasks, timeouts, cancellations | — |
| R-4 | Opt-in TCP mode (`BROWSER_CDP_TRANSPORT=tcp`) | PARTIALLY MITIGATED | Chrome outlives the backend, so it cannot depend on an in-process proxy; any local process can attach to the port | URL policy, click containment, cookie-less redirect pre-flight for documents (SEC-38) | Keep the default (pipe) |
| R-5 | WebRTC / non-HTTP traffic | IMPLEMENTED BUT NOT FULLY VERIFIED | `--force-webrtc-ip-handling-policy=disable_non_proxied_udp` set; not tested with a WebRTC fixture | — | Add a WebRTC fixture test |
| R-6 | Voice approvals can mishear | ACCEPTED RESIDUAL RISK | Speech recognition | Only exact option words accepted; transcript shown | Require a tap for purchases/payments |
| R-7 | Rate-limit and backoff state is in memory | ACCEPTED RESIDUAL RISK | Single local process | Restart resets counters | Persist if ever multi-process |
| R-8 | Registration open by default | ACCEPTED RESIDUAL RISK | Local app; first-run UX | 10/h/IP, 200/day, quotas, `ALLOW_REGISTRATION=false` | Turn off after creating accounts |
| R-9 | Duplicate-e-mail message on sign-up reveals that an account exists | ACCEPTED RESIDUAL RISK | Usability | Rate-limited | — |
| R-10 | Small offline password blocklist | PARTIALLY MITIGATED | No breached-password corpus shipped | ≥15 chars, pattern checks | Optional k-anonymity breach check |
| R-11 | Malware running as the same OS user can read profile dirs, the SQLite DB and the session-signing key file | ACCEPTED RESIDUAL RISK | Outside the app boundary | 0700 dirs/0600 key on POSIX; Chrome's own OS-level encryption of cookies | OS hardening, separate OS account |
| R-12 | The egress proxy port on 127.0.0.1 has no authentication | ACCEPTED RESIDUAL RISK | Local processes are already inside the boundary (R-11) | Same policy applies to every client; random port; stops with Chrome | Per-launch proxy credential if ever needed |
| R-13 | HTTPS deployment path (`__Host-` cookie, Secure) not exercised | IMPLEMENTED BUT NOT FULLY VERIFIED | App runs on http://127.0.0.1 | Code path sets Secure + `__Host-` on https | Test behind TLS if deployed |
| R-14 | Windows-specific behaviour (pipe transport, ACLs, start.ps1) | IMPLEMENTED BUT NOT FULLY VERIFIED | No Windows host in the session | Playwright supports pipe on Windows | Run `start.ps1` and the test suite on the Windows PC |
