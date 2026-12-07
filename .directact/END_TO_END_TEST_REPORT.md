# Direct Act — End-to-end test report (2026-12-07)

Legend: **live** = real Gemini model / real audio; **browser** = real Chrome driving the production build served by
the backend (scratch DB on :8011, never the app's real database); **scripted** = real Chrome + local sandbox site with
a scripted planner; **unit** = mocked provider.

| # | Test | Kind | Result |
|---|---|---|---|
| 1 | Speaker icon on an AI reply → real audio plays | browser + live | PASS: `/voice/speech` 200 audio/wav, `<audio>` currentTime advancing, all segments ended |
| 2 | Marathi voice | live + browser | PASS: genuine Marathi Gemini reply read as mr-IN ("AI voice · Marathi") |
| 3 | Indian English voice | live + browser | PASS (greeting/English reply, en-IN) |
| 4 | Hindi voice | live | PASS (test_voice live: hi-IN, 24 kHz mono, >1 s). Not clicked in the browser |
| 5 | Code-mixed Marathi–English | live | PASS (audio generated; Gemini-judged natural 8–9/10). Human listening still recommended |
| 6 | Human-in-the-Loop voice | browser + live | PASS once: real paused task ("Browser access needed") spoken in AI voice. Later runs hit the daily quota |
| 7 | Audio failure | unit + browser | PASS: 503 with reason; labelled browser voice for English; honest error for Marathi without a browser voice; network abort → "Cannot reach the Direct Act server for voice." |
| 8 | Email | live (sandbox) | PASS: spoken address understood, draft shown, Edit applied, single approval, sent and verified (test_task_intelligence_live, 2026-12-07) |
| 9 | Booking | live (sandbox) | PASS: compared options, one final confirmation, result verified |
| 10 | Video + Skip Ad | scripted (028a76b) | PASS on sandbox video with pre-roll; not run on YouTube |
| 11 | Forms and documents | scripted / unit | PASS (existing suites: test_task_intelligence, test_documents*) |
| 12 | Persistent memory | unit | PASS (test_memory*, test_memory_context) |
| 13 | Chrome (own profile) | — | NOT RUN: test_existing_chrome_real needs the team's running Chrome with remote debugging allowed |
| 14 | Mobile + desktop | browser | PASS at 1440×900, 1280×860 and 375/390 px: speaker, chat, HITL card, no horizontal overflow. No real phone |
| 15 | Full regression | — | backend **296 passed, 17 skipped** (real Chrome present; skips = live/opt-in); frontend vitest **29 passed**; oxlint 0 errors; `vite build` OK |

## Voice controls checked in the browser
Pause keeps position, Resume advances, Stop, Replay (served from the server cache, no new provider call),
only one clip at a time, status line shows engine + language + part.

## Problems found and fixed during testing
- First spoken segment could be one word ("नमस्कार!") followed by a wait; segmentation rewritten (no tiny chunks).
- `⏹` and similar symbols were read aloud; removed from speech text.
- The greeting streamed after the person's first message in a new conversation; it is now skipped then.
- CSP blocked `blob:` audio in the production build; `media-src 'self' blob:` added.
- **Tests wrote into the real `backend/directact.db`** (the first collected test module did not set a temp DB): 328
  test users and 8 test contact messages from all earlier runs are in it. `tests/conftest.py` now forces a temporary
  database for every run (verified: the file was not modified by the 296-test run). The old test rows were not
  deleted (the team should decide; they are users with @example.com / .test addresses).
- Daily free-tier quota (10 requests per model) is now recognised; the provider is not called again until reset.

## Not verified
Real ears / real speakers, Safari/iOS, a physical phone, the team's own Chrome profile, real third-party sites.
