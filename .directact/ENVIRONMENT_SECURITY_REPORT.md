# Environment Security — Report (2026-12-06)

No secret values appear in this report, in any terminal output of this work, or in any commit.

## What exists locally
| File | Status | Variable names (values never printed) |
|---|---|---|
| `.env` (repo root) | present, untouched (SHA-256 identical before/after), ignored by git | GEMINI_API_KEY, GOOGLE_API_KEY, GEMINI_API_KEYS, GEMINI_MODEL, CHROME_PROFILE (empty), HOST, PORT |
| `backend/.env` | present, untouched (SHA-256 identical before/after), ignored by git | LLM_PROVIDER, GEMINI_API_KEY, OPENAI_API_KEY (placeholder), APP_NAME, APP_VERSION, DEBUG, LOG_LEVEL, HOST, PORT, CORS_ORIGINS, DATABASE_URL, MAX_SESSION_DURATION_MINUTES, AUDIT_LOG_PATH, SCREENSHOT_PATH, CHROME_USER_DATA_DIR (empty), CHROME_EXECUTABLE_PATH (empty), BROWSER_DATA_DIR |
| `backend/.env.example` | tracked; placeholders only; new browser-mode settings documented | — |
| `.env.example` (root) | was untracked; placeholders only (checked); now committed with a note that the backend reads `backend/.env` | — |

Note: the backend loads only `backend/.env` (`app/core/config.py`). The root `.env` is not read by the app.

## Git tracking
- `.env` / `backend/.env` were **never** tracked or committed (`git log --all -- .env backend/.env '*.env'` is empty),
  so nothing had to be removed from the index and no history rewrite is needed.
- `.gitignore` now contains `.env`, `.env.*`, `!.env.example`, `!.env.template`, `.secrets/`, `secrets.local/`,
  `*.pem`, `*.key`, `*.log` (existing patterns kept). `git check-ignore -v` confirms `.env`, `backend/.env`,
  `.env.local`, `frontend/.env.production` are ignored and both templates are not.
- No `*.pem` / `*.key` / env files are tracked.

## Secret scan (Gitleaks is not installed; an exact-value scan was used instead)
Every secret-like value from both `.env` files (16 values: keys, secrets, DB URL) was compared in memory, printing only
counts and variable names:
| Area | Real secret matches |
|---|---|
| Full git history (`git log -p --all`) | 0 (two matches were `DATABASE_URL` and `OPENAI_API_KEY`, which equal the public placeholders in `.env.example`) |
| Staged / unstaged diffs, all non-ignored files | 0 real (same two placeholders) |
| `frontend/dist` production build | 0; no `AIza…`-shaped strings, no `VITE_`/GEMINI references in frontend source or build |
| `~/.directact-ai/*.json` | 0 |
| `logs/backend.err.log` (git-ignored) | 0 full keys, but the **last 8 characters** of the Gemini keys appear (old logging) |

## Gemini key handling (verified in code)
- Loaded only on the backend from `backend/.env` via pydantic-settings; never hardcoded; no frontend/Vite env use;
  not returned by any API route.
- **Fixed:** `llm_service.py` logged the last 8 characters of each key (`key=...xxxxxxxx`). It now logs a one-way
  fingerprint (`fp:` + 8 hex chars of SHA-256), which reveals no characters of the key.

## Recommendations / user actions
1. **Rotate the Gemini API keys** in Google AI Studio (https://aistudio.google.com/apikey). They were pasted into a chat
   message, and fragments are in an old local log file. Then put the new values into `backend/.env` yourself.
2. Optionally delete `logs/backend.err.log` (local, git-ignored) after rotating.
3. The installed code asks Gemini for `gemini-2.5-flash`, which Google now answers with "no longer available to new
   users" (seen in a test run). Gemini chat will fail until the model name is updated — a separate small change.
4. Nothing was pushed. Push yourself when ready: `git push origin main`.
