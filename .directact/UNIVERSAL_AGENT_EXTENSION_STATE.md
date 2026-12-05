# Universal Agent Extension — State (all phases VERIFIED)

| Phase | Status | Evidence |
|---|---|---|
| U1 memory model/service/redaction/hooks/API | VERIFIED | tests/test_memory.py, WS memory API test |
| U2 recall answers + continue task | VERIFIED | tests/test_memory_context.py, WS recall/resume tests |
| U3 documents/PDF + downloads | VERIFIED | tests/test_documents.py, tests/test_documents_real.py (real Chrome) |
| U4 intelligent interactions | VERIFIED | tests/test_interactions_real.py (real Chrome), tests/test_policy_ads.py |
| U5 History panel + resume_task_id + docs | VERIFIED | vitest 10 tests, tsc + vite build, UI e2e (real Chrome) |

Test runs (2026-12-06):
- Backend, cloud container with real Chrome: 117 passed, 1 skipped (RUN_FULL_120S_TEST-gated realtime test).
- Backend, device VM (no Chrome): 101 passed, 17 skipped (real-Chrome tests).
- Frontend: tsc -b OK, vitest 10 passed, vite build OK.
- UI e2e (real Chrome, built dashboard + real backend): task → History lists it (Cancelled, Continue), search hit
  and honest no-match, detail timeline (Asked you / You replied), delete — no page errors.

Scenario coverage (extension prompt's 15 scenarios, sandbox sites): generic tasks on local test sites; memory
recall with provenance; ambiguity → ask; resume after 120 s timeout from checkpoint; user isolation; deletion;
PDF page references; downloads (executable refused); ads refused / skip-ad allowed; consent/dialogs; unexpected
navigation flagged; CAPTCHA hand-off verified; password-manager-assisted sign-in (no password handling);
consequential actions confirmed (existing policy); Chrome never closed by tasks.

Known limitations:
- Recall search is keyword/FTS5 (porter stemming), not embedding-based semantic search.
- Ad detection is heuristic (generic markers, rel=sponsored, ad-network click URLs, "Sponsored" badges).
- Scanned (image-only) PDFs have no extractable text (no OCR).
- Chrome's password-manager prompt is shown by Chrome; the user must pick the account and press Sign in.
- Pre-existing: the top-bar profile selector overlaps text at narrow widths when no profile is authorized.

Git: extension committed locally (see CHANGELOG). Push to github.com/DirectAct-AI/DirectAct-AI still has to be run
from the user's own terminal: `git push origin main`.
