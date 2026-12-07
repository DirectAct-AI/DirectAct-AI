# Direct Act — Brand Website Plan (2026-12-07)

## Goal
Turn the single landing page into a multi-page public website for Direct Act (React + JSX + Tailwind 4 + Motion,
no TypeScript) that explains the product accurately, presents the two Project Creators and the project guidance,
and leads into the existing app (`/signup`, `/login`, `/app`) without changing it.

## Decisions
- **Evolve, don't replace, the identity.** The existing mark (forward chevron + live node on a rounded square), the
  ember/signal palette and the "trace" motif were already original and shared with the app. The website builds on
  them so the public site and the workspace read as one brand. See `BRAND_DESIGN_SYSTEM.md`.
- **Separate shell for the public site** (`src/site/SiteLayout.jsx`): own nav, mobile menu, footer and intro. The
  `/app` workspace keeps `layouts/AppShell.jsx` untouched.
- **No new dependencies.** Motion, lucide-react, Tailwind 4 and React Router were already installed. 3D stays
  CSS-only (perspective planes); no Three.js, GSAP or Lottie — not worth their weight here.
- **Real contact backend**: `POST /api/v1/contact` stores messages in the app's SQLite DB (`contact_messages`).
  Nothing is emailed (no verified address exists), and the page says where messages go.
- **Accuracy rules**: every person/institution fact lives in `src/site/content.js` and is listed in
  `BRAND_CONTENT_REFERENCE.md`. Features list only implemented behaviour (checked against the backend code/README).

## Pages
| Route | Page | Notes |
|---|---|---|
| `/` | Home | hero + live trace visual, pillars, real app screenshot, capabilities, flow, creators, guidance (compact), CTA |
| `/features` | Features | 5 groups, all implemented features; "what it does not do" |
| `/how-it-works` | How it works | animated 7-stage flow, stage detail with examples, HITL triggers, 120 s, connect Chrome |
| `/about` | About | problem, principles, vision, **creators → guidance** (in that order) |
| `/creators` | Our creators | creator cards, guidance section, affiliation note (`/team` redirects here) |
| `/security` | Security and trust | safeguards from the actual security model + limits |
| `/faq` | FAQ | 14 answers from the implementation |
| `/contact` | Contact | validated form + honeypot + timing + rate limit; creator LinkedIn links |
| `/privacy`, `/terms` | Legal | written from actual behaviour; "legal review" flags |
| `*` | 404 | branded, `noindex` |

Old `/about` → `/#how` and `/contact` → `/` redirects were replaced by the real pages.

## Phases (status in BRAND_WEBSITE_STATE.md)
1 audit · 2 identity/design system · 3 shell + intro · 4 pages · 5 contact backend · 6 SEO · 7 responsive/browser QA · 8 docs + commit.
