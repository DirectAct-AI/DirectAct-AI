# Direct Act — Brand Website State (updated 2026-12-07)

## Status: implemented and tested locally (committed locally, not pushed)

| Phase | Status |
|---|---|
| 1 Repository/frontend audit | done |
| 2 Identity + design system | done (`BRAND_DESIGN_SYSTEM.md`) |
| 3 Site shell, nav, footer, intro animation | done |
| 4 Pages (Home, Features, How it works, About, Creators, Security, FAQ, Contact, Privacy, Terms, 404) | done |
| 5 Contact backend endpoint | done |
| 6 SEO (titles, meta, OG/Twitter, canonical, sitemap, robots, manifest, icons) | done |
| 7 Responsive + browser QA | done (see results) |
| 8 Docs, changelog, local commit | done |

## Files
New — frontend: `src/site/{content.js,pages.js,contactValidation.js,ui.jsx,SiteLayout.jsx,Intro.jsx,Seo.jsx,HeroScene.jsx,Flow.jsx,People.jsx}`,
`src/site/pages/{Home,Features,HowItWorks,About,Creators,Security,Faq,Contact,Legal}.jsx`, `src/site/__tests__/site.test.js`,
`public/assets/team/*.webp`, `public/assets/product/*.webp`, `public/{og-image.png,favicon-32.png,apple-touch-icon.png,icon-192.png,icon-512.png,site.webmanifest}`.
New — backend: `app/models/contact.py`, `app/api/routes/contact.py`, `tests/test_contact.py`.
Modified: `frontend/src/App.jsx` (public routes), `frontend/src/pages/NotFound.jsx` (branded, inside site layout),
`frontend/src/lib/api.js` (`contactApi`), `frontend/src/styles/index.css` (site utilities), `frontend/index.html` (meta/OG/icons),
`frontend/vite.config.js` (sitemap/robots generation), `backend/app/api/router.py`, `backend/app/core/database.py` (register table),
`backend/app/core/spa.py` (only Vite's flat `assets/*` files are cached immutable; `assets/team/…` revalidate).
Removed: `frontend/src/pages/Landing.jsx`, `frontend/src/components/brand/BrandScene.jsx` (replaced by the site).
Untouched: workspace/app shell, auth, browser/Chrome code, `.env`.

## Tests executed (actual results)
- `npm test` — 7 files, 21 tests passed (6 new site tests: exact guidance phrase, creator names/photos/LinkedIn URLs, institution, page meta, contact validation).
- `npm run build` — passes; sitemap.xml + robots.txt emitted; CSP meta still injected.
- `npm run lint` — 0 errors (only the existing "only-export-components" warning type).
- `pytest tests/test_security.py tests/test_spa_serving.py tests/test_contact.py tests/test_config_secret.py` — 73 passed.
- Real-Chrome (headless, Playwright) against a temporary backend on :8001 serving `dist/` with a throw-away DB:
  - 11 routes × 10 viewports (320, 375, 390, 430, 768, 1024, 1280, 1440, 1920, 844×390): **no horizontal overflow, no JS errors**.
    The only console entries are the expected 401 from the anonymous `/auth/session` check the app makes on load.
  - Titles unique per page; 404 has `noindex`.
  - Intro: shows on first visit, gone after 1.75 s; not replayed on route change or reload in the same session; Skip works;
    no intro with reduced motion, content visible.
  - About: section order creators → guidance; guidance text exactly "Under the Guidance of Ms. A. R. Bankar Ma'am".
  - Creator cards: correct name ↔ photo ↔ LinkedIn mapping; images load (responsive 480w chosen at 1280 DPR 1).
  - Contact: empty submit shows 3 field errors; valid submit shows "Message received." and the row is in `contact_messages`.
  - `/app` signed out redirects to `/login`; login and signup forms render.
  - Screenshots reviewed in dark and light at 1440 and 375.

## Not verified / remaining
- Not tested on physical iOS/Android devices or Safari/Firefox (Chrome only, with device-size emulation).
- Signed-in flow through the site → `/app` workspace not exercised in this session (routes unchanged).
- LinkedIn URLs are linked exactly as supplied; not opened (LinkedIn requires sign-in).
- Legal review of Privacy/Terms; public `SITE_URL`; whether contact messages should also be emailed.
- The running backend on :8000 must be restarted to pick up the new `/api/v1/contact` route.

## Exact next step
Restart the backend (`./start.ps1`), open http://127.0.0.1:8000, review the site; for a public deployment build with
`$env:SITE_URL="https://<domain>"; npm run build` and fill in the "Legal review" items.

## Regenerating brand PNGs
Render the SVG mark at 32/180/192/512 px and the 1200×630 OG card with headless Chrome (script used:
scratchpad `brand_assets.py`, fonts embedded as data URIs from `node_modules/@fontsource-variable`).
