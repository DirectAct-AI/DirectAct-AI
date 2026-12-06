# Direct Act — Frontend Design System

## Brand idea: "the trace"
Direct Act turns a sentence into a path of real browser actions. The identity is built on that path:
a **trace line** (thin ember line with nodes) that links instruction → steps → verified result.
The mark is a forward chevron whose tip is a cursor point ("direct" + "act"), drawn on a rounded square.

## Color (no purple AI gradients)
| Token | Dark (default) | Light | Use |
|---|---|---|---|
| ink-950 / paper-50 | #0A0D12 | #F7F5F0 | app background |
| surface | #10151C | #FFFFFF | panels |
| raised | #161C25 | #F0EDE6 | inputs, hover |
| line | #232B37 | #E2DDD3 | borders |
| text | #ECEFF3 | #14181F | primary text |
| muted | #8A94A3 | #5E6673 | secondary text |
| **ember-500** | #FF5B1F | #E84A10 | brand / primary action / trace |
| signal-400 (teal) | #22C7B2 | #0E9384 | live / verified / success |
| amber-400 | #F5B53D | #B7791F | waiting for you / warnings |
| danger-400 | #F2555A | #D63A3F | failed / destructive |
Contrast: text/muted on all surfaces ≥ 4.5:1; ember on ink used for large/UI elements and on-ember text is ink.

## Typography
- Display: **Bricolage Grotesque Variable** (headlines, wordmark, numbers) — characterful, not generic.
- UI/body: **Geist Variable**; code/URLs/timers: **Geist Mono Variable**. Self-hosted (fontsource), no CDN.
- Fluid scale with clamp(): display 2.25–4.5rem, h1 1.75–2.5rem, body 0.9375–1rem.

## Shape, space, depth
- Radius: 10px controls, 16px panels, 22px composer/hero cards. 4px spacing grid.
- Depth by tone + 1px line, not heavy shadows; one soft shadow for floating layers.
- Trace motif: 2px ember line + 8px nodes for task steps; teal nodes when verified.

## Motion (Motion for React + CSS)
- 160–260ms ease-out for UI; message/step enter: fade + 6px rise; panels: slide 16px.
- Waiting state: slow pulse on the amber node only. No background animation, no particles.
- `prefers-reduced-motion`: all motion → instant; 3D tilt disabled.

## 3D
- CSS-only "browser planes" hero: three layered translucent panes in perspective with the trace running
  through them; pointer tilt only on hover-capable fine pointers; static on mobile/reduced motion. No WebGL.

## Layout & responsiveness
- Breakpoints: sm 640, md 768, lg 1024, xl 1280, 2xl 1536. Content max widths: chat 760px, pages 1120px.
- ≥1024: left nav rail + workspace (conversations column + thread + live panel ≥1280).
- 768–1023: nav rail (icons) + thread; live panel as slide-over.
- <768: top bar + bottom tab bar (5 items), conversations/live panel as sheets; composer docked above the
  tab bar with safe-area insets; `100dvh`, `env(safe-area-inset-*)`, `interactive-widget=resizes-content`.
- Touch targets ≥ 44px; hover styles only under `@media (hover:hover)`.

## Navigation (5 primary)
Workspace · History · Documents · Browser · Settings.
