# Frontend Transformation — State (all phases VERIFIED, 2026-12-06)

## What exists
- `frontend/` is React 19 + JavaScript/JSX only (no .ts/.tsx/tsconfig/@types/typescript), Vite 8, Tailwind 4
  (tokens in src/styles/index.css, light/dark/system), Motion 15 (motion/react), lucide-react, self-hosted
  Bricolage Grotesque / Geist / Geist Mono. Removed: immer, clsx, date-fns, old CSS (index.css/App.css/pages.css).
- Routes: / (landing, CSS-3D brand scene, lazy), /login, /signup, /app (workspace), /app/c/:id,
  /app/history, /app/documents(?doc=), /app/browser, /app/settings, 404. Old /dashboard → /app,
  /about → /#how, /contact → / (the old contact form had no backend and was removed).
- Shell: ≥1024 sidebar (nav + recent conversations + Chrome status + account); 768–1023 icon rail;
  <768 top bar + 5-tab bottom bar; global "Direct Act needs you" banner when a request is pending elsewhere.
- Workspace: welcome + suggestions, markdown messages, composer (Auto/Browser task, voice dictation, stop),
  HITL card (kind label, message, options, text + voice reply, spoken prompt, 120 s countdown, stop task),
  live trace (task_state_changed + task_step_* only), live browser screenshots; xl side panel, sheet below xl.
- History: filters, server search with provenance, day groups, detail dialog (timeline, files), continue, delete.
- Documents (new backend GET /memory/artifacts[/{id}]): list + filter, PDF preview (stored files), extracted
  pages with page nav + find + highlight, download, open source, "Ask about it".
- Browser: profiles authorize/activate/revoke, connect, quit (confirm), status, latest view.
- Settings: account/sign out, theme, voice (read aloud, test, input availability), retention, delete all.
- Backend touch-ups: greeting/stub/system prompt now say "Direct Act".

## Tests (actual runs)
- vitest: 12 passed (socket events → store, task model, countdown, voice, formatting). oxlint: 0 warnings.
- vite build OK (react 72 kB gz, motion 53 kB gz, markdown 49 kB gz lazy, pages lazy-loaded).
- Backend pytest (cloud, real Chrome): 118 passed, 1 skipped (120 s realtime gated).
- Playwright e2e on real Chrome against built app + real backend (one origin): signup → workspace,
  suggestion prefill, Browser-task HITL card with live countdown → Deny → cancelled; no-reply timeout notice;
  chat; history (filters, search hit + no-match, detail, document link); documents (PDF preview, page nav, find,
  ask-about prefill); browser page; theme persists after reload; deep-link refresh. 0 console/page errors.
- Responsive sweep (Playwright): 320×640, 375×812, 390×844, 430×932, 844×390 landscape, 768×1024,
  1024×768, 1280×800, 1440×900, 1920×1080 × landing/workspace/history/documents/browser/settings
  (+ light theme at 390 and 1440): no horizontal overflow or off-screen elements after fixes; HITL card at
  320/390/768 with 44 px touch targets and the live-task sheet.

## Known gaps (documented, not faked)
- File attachments in the composer: the backend has no upload API, so no attach button is shown.
- No real-device (physical phone) testing was possible here; emulated viewports only.
- The backend greeting is still sent once per new conversation (now brand-consistent).
