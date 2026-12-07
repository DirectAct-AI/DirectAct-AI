# Direct Act — Brand Design System (public website)

Extends `FRONTEND_DESIGN_SYSTEM.md` (the app). Same tokens, fonts and mark, so site and workspace are one brand.

## Brand idea: Signal → Act
A live **signal** (teal node) becomes an **act** (ember chevron moving forward). The **trace** — a thin ember line with
nodes — links an instruction to steps to a checked result. Every visual on the site is built from these three things:
node, chevron, trace. No purple gradients, no particles, no stock imagery.

## Identity
- **Mark**: rounded square (ink), ember chevron whose tip is a cursor point, teal node on its left (`components/brand/Logo.jsx`).
- **Wordmark**: `direct·act`, Bricolage Grotesque 600, tracking −0.03em, ember middle dot.
- **Tagline**: "Say it. Watch it happen."
- Assets: `public/favicon.svg`, `favicon-32.png`, `apple-touch-icon.png`, `icon-192/512.png`, `og-image.png` (1200×630),
  `site.webmanifest`. Regenerate PNGs by rendering the SVG mark (see BRAND_WEBSITE_STATE.md).

## Color (tokens in `src/styles/index.css`, dark and light)
| Role | Dark | Light |
|---|---|---|
| bg / surface / raised | #0A0D12 / #10151C / #161C25 | #F7F5F0 / #FFFFFF / #F0EDE6 |
| ember (brand, primary action, trace) | #FF5B1F | #E04A0F |
| signal (live, verified) | #22C7B2 | #0E8A7C |
| amber (waiting for you) | #F5B53D | #A86B10 |
The site follows the person's theme (system by default). Ember is used for one primary action per view.

## Type
Display: Bricolage Grotesque Variable · UI: Geist Variable · Mono labels/eyebrows: Geist Mono Variable (all self-hosted).
`text-fluid-hero` clamp(2.35rem → 5.25rem), `text-fluid-h1` clamp(1.6rem → 2.5rem). Eyebrows: mono, 11px, caps, 0.16em, with a teal node.

## Components (`src/site/`)
`ui.jsx` Container (1200px max), Reveal (fade+rise on view), Eyebrow, SectionHeading, PrimaryButton/SecondaryButton,
PageHero, CtaBand, Prose · `People.jsx` CreatorCard, CreatorsGrid, GuidanceSection, LinkedInIcon · `Flow.jsx` FLOW_STAGES,
FlowStrip · `HeroScene.jsx` · `Intro.jsx` · `Seo.jsx`.
Radii: 10px controls, 16–20px cards, 24px feature panels. Depth by tone + 1px lines; one soft shadow on hover/float.

## Motion language
- Ease `[0.22, 1, 0.36, 1]`; reveals 600 ms, 18px rise, once per element.
- **Intro** (`Intro.jsx`, ~1.75 s): node pops → chevron is drawn forward from it → click ripple on the tip → wordmark letters
  rise → tagline → curtain lifts upward. First visit per browser session only (`sessionStorage.directact_intro_seen`),
  skip button / click / any key, silent, never with `prefers-reduced-motion`, not on `/app` or auth routes.
- **Hero** (`HeroScene.jsx`): instruction → steps tick to teal one by one → ends on an amber "Place the order?" with
  Approve / Not now and a countdown, then loops. CSS-3D planes (the person's other tabs behind); pointer tilt only on
  fine pointers; flat on mobile; finished state shown still with reduced motion.
- **Flow** (`Flow.jsx`): seven stages light up in sequence only while on screen.
- Hover: cards lift 4px, creator photos scale 1.035, the ember trace accent on creator cards grows full width.

## 3D
CSS perspective only (hero). No WebGL: the brand needs no scene, and it keeps mid-range phones fast.

## Responsive
Tested 320, 375, 390, 430, 768, 1024, 1280, 1440, 1920 and 844×390 landscape — no horizontal overflow on any page.
Nav collapses below 1024px to a full-screen menu (Esc closes, body scroll locked). Touch targets ≥ 44px.
