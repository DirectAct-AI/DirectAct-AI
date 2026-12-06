# Frontend Transformation — Plan
Statuses: NOT_STARTED | IN_PROGRESS | COMPLETED | VERIFIED

| # | Phase | Status |
|---|---|---|
| F1 | Audit + design direction (FRONTEND_DESIGN_SYSTEM.md) | VERIFIED |
| F2 | JS-only toolchain: remove TS, Tailwind 4 tokens, fonts, motion | VERIFIED |
| F3 | Core: api.js, stores, socket hook, voice/countdown libs (ported, tested) | VERIFIED |
| F4 | Brand + public pages (landing w/ CSS 3D, login, signup) | VERIFIED |
| F5 | App shell + navigation (rail / bottom bar / sheets) | VERIFIED |
| F6 | Workspace: conversations, thread, composer (text+voice), suggestions | VERIFIED |
| F7 | Live execution tracker + live view | VERIFIED |
| F8 | Human-in-the-loop card (kinds, countdown, voice) | VERIFIED |
| F9 | History page | VERIFIED |
| F10 | Documents page (+ backend list/detail endpoints) | VERIFIED |
| F11 | Browser page (profiles, connect, status, live view) | VERIFIED |
| F12 | Settings (account, voice, theme, memory retention/delete) | VERIFIED |
| F13 | Build, vitest, Playwright e2e + 9-viewport responsive checks, polish | VERIFIED |

Audit findings: React 19/Vite 8/Tailwind 4 present but ~7k lines TS + 2.2k lines hand CSS; Contact page form
was fake (no backend) → removed; "desktop automation" only in index.html meta; file attachments have no
backend upload API → not offered (documented gap); documents had no list API → added GET /memory/artifacts.
