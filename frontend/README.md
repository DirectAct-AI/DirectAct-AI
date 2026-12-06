# Direct Act — frontend

React 19 + **JavaScript (JSX)** + Vite + Tailwind CSS 4 + Motion. No TypeScript.

```bash
npm install
npm run dev     # http://127.0.0.1:5173 (proxies /api and /ws to the backend on :8000)
npm test        # vitest (pure logic: socket events, task model, countdown, voice, formatting)
npm run build   # production build in dist/
```

Structure: `src/lib` (API client, WebSocket, voice, countdown, task model), `src/store` (Zustand),
`src/components` (brand + UI primitives), `src/layouts/AppShell.jsx` (navigation), `src/features/*`
(workspace, history, documents, browser, settings), `src/pages` (landing, auth).
Design tokens and rules: `.directact/FRONTEND_DESIGN_SYSTEM.md`.
