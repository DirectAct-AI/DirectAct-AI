# Universal Agent Extension — Plan
Statuses: NOT_STARTED | IN_PROGRESS | BLOCKED | COMPLETED | VERIFIED

## U1 — Memory data model + MemoryService + recording hooks — VERIFIED (78 passed, 10 skipped on VM)
Models (memory.py), FTS5, redaction, MemoryService (record/search/get/delete, user isolation), hooks in
orchestrator (task start/outcome), BrowserAgent (executed/verified/failed/extracted events, checkpoint per step),
HITL (intervention/user_response/decision). Tests: unit + WS integration.

## U2 — Context retrieval + task continuation + memory API — VERIFIED (94 passed, 10 skipped on VM)
Memory-grounded answers for questions about past work (provenance labels, ask when ambiguous); resume intent →
pick unfinished task (HITL if several) → BrowserAgent resumes with checkpoint context after verifying live page;
REST: GET /memory/tasks, /memory/tasks/{id}, /memory/search, DELETE task / memory / all. Tests.

## U3 — Documents/PDF + downloads as generic agent capabilities — VERIFIED (real Chrome, cloud container)
Actions read_document (current page or URL, via browser context request → pypdf, page refs) and download (expect
download) → ArtifactReference + knowledge memory; retrieval prefers original artifact. Tests with local PDF.

## U4 — Intelligent interactions — VERIFIED (real Chrome: 116 passed, 1 skipped [120 s realtime])
Inspector signals for overlays/consent/skip-ad/sponsored links; policy: never click ads/sponsored; click requires
purpose + expected verification in plan; post-action unexpected-change detection; CAPTCHA wait → verify cleared.
Password manager: native autofill is user-side (HITL), never read. Tests.

## U5 — Frontend memory/history panel + docs + final verification — VERIFIED
History tab (search, task detail, continue, delete), docs, full test run, acceptance table.
