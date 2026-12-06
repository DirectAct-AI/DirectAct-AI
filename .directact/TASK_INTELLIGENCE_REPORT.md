# Task Intelligence Improvement — Report and State (2026-12-07)

Status: **VERIFIED** (scripted tests on real Chrome + the same scenarios with the real AI model on a local sandbox).
Nothing is pushed. No real e-mail, purchase, registration or account was touched in testing.

## Why the agent stopped after reaching a website (root causes found in the code)

1. **No understanding step.** `BrowserAgent` gave the planner only the raw instruction and asked for one next
   action. Nothing worked out the final outcome, the facts the user gave, the content to write, what was
   missing, or how success is proven — so after the navigation the model often had no idea what "finished" meant.
2. **The planner was told to ask instead of write.** The rule "if information is missing … use ask_user" made the
   model ask the user for subjects/messages it should compose itself, which looks like the task stalling.
3. **Model calls ignored their settings.** `GeminiProvider.complete()` called `generate_content(prompt)` with the
   chat client's defaults: temperature 0.7, 2048 output tokens and the *chat persona* system prompt, no JSON mode.
   Thinking models spend part of that output budget before answering, so planner JSON could arrive truncated →
   "invalid model output" twice → the task paused after the first page.
4. **Wrong start site from e-mail addresses.** The router took the first host-like token as the start URL, so
   "email bob@company.org …" opened `https://company.org`, and "report.pdf" looked like a site.
5. **"Send an email …" was not always routed to the browser** (no imperative-operation cue), so the chat model
   just wrote text.
6. **Rich-text editors were invisible as fields.** Contenteditable bodies (most mail/compose/comment editors) had no
   textbox role and no value, so the planner could not find the message body or check what it typed.
7. **No read-back of typed values**, approvals that did not show what would be sent, and a verifier that only had
   the raw instruction to judge against.
8. **A missing/over-limit model silently returned stub output** (`{"action":"done"}`) to the planner.

## What changed (generic — no site, task, template or field mappings)

| Area | Change | Files |
|---|---|---|
| Understand | New understanding step: goal, final outcome, deliverable, start site (only when named/implied), facts given, **content written now** (subjects, bodies, descriptions …), assumptions, *critical* missing info, plan, steps needing approval, success criteria. Critical facts the model "provided" but the user never said (e-mail addresses, phone numbers, amounts) are turned into questions. | `services/browser/task_understanding.py` (new) |
| Clarify | Critical missing information is asked **once, before acting**, through the existing HITL (120 s); the answer is fed back into understanding. | `agent.py::_understand` |
| Plan/act | Planner prompt carries the brief, prepared content (to type verbatim), progress so far, available files, and rules: reaching the site is not the end; match fields by label/name/placeholder/type; write missing wording itself; confirm chips/autocomplete; check every required field before the final click; recover instead of repeating. | `agent.py::_planner_prompt` |
| Primitives | `fill_form` (several fields in one step; text, dropdowns, checkboxes; each value read back), `upload` (only files Direct Act holds for this user; no paths; always needs approval), `type` read-back + 8 000-char limit. | `browser/actions.py` |
| Page understanding | Rich-text editors as `textbox rich-text` with their content; field `name`, separate placeholder, `required`, `INVALID`, file inputs (even hidden), selected option, page alerts/validation messages, and for submit buttons how many data fields the form sends. | `browser/inspector.py` |
| Authorization | Approval message now shows the action, **why**, the **consequence**, and the **values that will actually be submitted** (read from the live page) or the prepared content; warns when the same consequential action was already done in this task. Submitting a form with ≥2 data fields now needs approval even when the button is not called "Submit" (e.g. "Complete registration"); a Reply/Forward *link* (only opens a composer) no longer does. Approval stays bound to the exact action fingerprint. | `agent.py::_perform/_review_details`, `action_policy.py` |
| Recovery | An identical action on an unchanged page that did nothing last time is not repeated (3× → ask the user). Approved actions that fail are flagged and need a fresh approval. | `agent.py` |
| Verification | Verifier judges the outcome against goal/outcome/success criteria (not the plan), distinguishes information tasks, and reports an execution state: `website_opened`, `information_found`, `form_populated`, `draft_prepared`, `action_submitted`, `action_completed`, `result_verified`. The final summary includes the state. | `agent.py::_verify_done`, `AgentResult.state` |
| Memory | Brief saved in the checkpoint and as a `planned` event; resume context reuses the earlier prepared wording (a resumed task does not silently send different text). | `agent.py`, `memory_context.py` |
| Models | Per-call temperature/output budget, JSON mode and a reasoning system prompt (not the chat persona) for planning calls; honours rate-limit `retry_delay` (≤65 s); never returns stub output to the planner — reports "model unavailable" and the agent asks Retry/Cancel. | `llm_service.py` |
| Routing | Start URL ignores e-mail domains, file names and "e.g."; imperative operations (send, reply, submit, register, upload, update, cancel …) route to the browser; "how do I send an email" stays a question. | `task_router.py` |
| UI | `task_plan` event: the task card shows a collapsible plan (goal, finished-when, steps, **content I prepared**, what will need approval). | `socket.js`, `TaskTracker.jsx`, `taskModel.js` |

Unchanged: Chrome connection/profile handling, egress proxy, network policy, HITL manager and its 120 s timeout,
memory isolation, Chrome never closed, no TypeScript, no extension, no desktop automation.

## Tests actually run

- Backend full suite: **259 passed, 9 skipped** (8 skipped = live-AI tests, opt-in; 1 = existing 120 s real-time test).
- New scripted real-Chrome tests (`tests/test_task_intelligence.py`, 12): compose with prepared content + overlay +
  rich-text + 3 read-backs + approval showing recipient/subject/body; denied send sends nothing; 6-field
  registration (text/email/tel/date/select/checkbox) with approval listing values; no blind repeats; critical
  question asked before acting and fed back; uploads limited to the user's own files (path traversal refused);
  understood start URL used; brief parsing; invented critical facts → questions; router; resume reuse.
- **Live with the real model** (`tests/test_task_intelligence_live.py`, `DIRECTACT_LIVE_AI=1`, Gemini
  `gemini-3.5-flash-lite`, local sandbox site, headless throwaway Chrome): **8/8 passed** —
  1 content writing (e-mail composed by the AI, sent after approval, server received it),
  2 multi-field form (registration stored with correct date/session/diet), 3 research/comparison (cheapest
  27-inch monitor and price), 4 PDF question (Q3 revenue, offices), 5 account update (display name changed),
  6 multi-step read-and-reply (recovered from an unexpected overlay that blocked Send), 7 confirmation
  (approved sends; denied send not sent), 8 missing recipient asked then used, 9 unexpected page state
  (overlay), 10 follow-up: denied task resumed from its checkpoint reused the same subject.
- Frontend: vitest 15 passed, oxlint (no new warnings), vite build OK.

## Known limitations / not verified

- Not run against real third-party sites or the user's own Chrome in this session (by design: no real sends or
  purchases). The live tests use a local sandbox.
- Gemini free tier has a per-minute request limit; long tasks may pause up to ~1 minute while it resets.
- The understanding step may infer a common service (e.g. a well-known mail site) when the user does not name
  one; it asks only when nothing indicates which account.
- Rich-text editors may render blank lines slightly differently from the typed text (content is the same).

## Resume instructions

Live tests: `cd backend; $env:DIRECTACT_LIVE_AI="1"; python -m pytest tests/test_task_intelligence_live.py -s`
