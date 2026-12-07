# Direct Act — Brand identity (assets)

The identity itself (Signal → Act idea, colors, type, motion) is defined in `BRAND_DESIGN_SYSTEM.md`. This file lists
the logo variants added on 2026-12-07 and where each is used.

## Logo files (`frontend/public/brand/`, served at `/brand/...`)
| File | Use |
|---|---|
| `directact-logo-primary.svg` | Default lockup (mark + wordmark) on light/white backgrounds, documents |
| `directact-logo-on-light.svg` | Lockup on the brand's warm light surface (#F7F5F0), with padding |
| `directact-logo-on-dark.svg` | Lockup on the brand's ink background (#0A0D12), with padding |
| `directact-logo-mono-black.svg` / `-mono-white.svg` | One-colour print, embossing, partner pages |
| `directact-icon.svg` | Compact icon (app icon, avatar, social profile) |
| `directact-icon-mono-black.svg` / `-mono-white.svg` | One-colour compact icon |
| `directact-logo-animated.svg` | Animated lockup: node pops → chevron is drawn forward → tip ring → wordmark rises (~1.6 s, once). Static with reduced motion. |

The wordmark is real outlines of Bricolage Grotesque 600 (no font needed to display the files), tracking −0.03em,
ember middle dot. Regenerate with the script described in the commit (fontTools instancer + SVGPathPen).
Favicons, PWA icons and the 1200×630 social image already existed (`public/favicon.svg`, `icon-192/512.png`,
`apple-touch-icon.png`, `og-image.png`).

In the app the same motion plays on the empty workspace (`<LogoMark animated />`, CSS in `styles/index.css`).

## Rules
Clear space = the node's diameter on every side. Minimum size: icon 16 px, lockup 96 px wide. Never recolour the
chevron except in the mono versions, never place the colour lockup on mid-tone photos, never add effects.
