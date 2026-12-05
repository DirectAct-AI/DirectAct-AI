# Universal Memory Spec (extension)

One generic, user-isolated memory architecture shared by every kind of browser task (no per-activity tables).

## Entities (backend/app/models/memory.py, created by init_db / create_all; FTS5 via migration hook)
- **BrowserTask** — one row per DirectAct task: id (= task/action id), user_id, session_id (conversation ref),
  instruction, status (running|waiting|completed|failed|terminated|cancelled), outcome_summary (verified only),
  final_url, sites (JSON list of hosts), checkpoint (JSON: objective, completed actions, current url/tab, extracted
  info, pending/next action, blocking issue), error, created_at/updated_at/completed_at.
- **TaskEvent** — timeline: kind ∈ requested | planned | executed | verified | failed | navigation | extracted |
  intervention | user_response | user_decision | checkpoint | outcome; summary, url, data JSON, created_at.
  Distinguishes requested vs executed vs verified vs user-confirmed (spec §4C).
- **MemoryRecord** — retrievable knowledge: category ∈ conversation | task | artifact | knowledge | decision |
  execution; provenance ∈ observed | verified | user_provided | agent_summary; title, content (redacted),
  source_url, task_id, session_id, metadata JSON. Full-text index `memory_fts` (SQLite FTS5) with LIKE fallback.
- **ArtifactReference** — documents/downloads: kind, filename, source_url, storage_path (under
  <browser_data_dir>/artifacts/<user_id>/), sha256, size, mime, page_count, summary.
- Conversations/messages reuse existing `sessions` / `messages` tables (already persistent, user-owned).

## Rules
- Only tasks the user asked DirectAct to perform are recorded (no ambient browsing capture).
- Content is redacted before storage: card numbers (Luhn), CVV/CVC, passwords/secrets, bearer/JWT tokens, OTP codes.
- Every query filters by user_id; deleting a task deletes its events, memories and artifact files.
- Never store intended results as completed: outcome_summary is set only from a verified agent result.
- Retrieval labels each item with its source, date and status; the answer must not invent unseen facts.
