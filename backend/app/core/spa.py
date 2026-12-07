"""Serve the built React app (frontend/dist) from the backend — the production setup.

- one origin for UI, API and WebSocket (cookies stay SameSite=Strict, no CORS needed)
- hashed files under /assets get a one-year immutable cache; index.html is never cached
- client-side routes fall back to index.html; API-looking paths never do
- dotfiles, source maps and anything outside dist are refused
- no Vite dev server, HMR client or dev middleware is involved
"""
from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

logger = logging.getLogger(__name__)

_NOT_SPA = ("api/", "api", "ws/", "ws", "docs", "redoc", "openapi.json")


def default_dist_dir() -> Path:
    return Path(__file__).resolve().parents[3] / "frontend" / "dist"


def mount_spa(app: FastAPI, dist_dir: Path) -> bool:
    dist = dist_dir.resolve()
    index = dist / "index.html"
    if not index.is_file():
        logger.warning("Frontend build not found at %s — run `npm run build` in frontend/ "
                       "(the API still works; the UI is not served)", dist)
        return False

    def _index() -> FileResponse:
        return FileResponse(index, media_type="text/html", headers={"Cache-Control": "no-store"})

    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    async def spa_root():
        return _index()

    @app.api_route("/{full_path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    async def spa_files(full_path: str, request: Request):
        if full_path.startswith(_NOT_SPA) or full_path in _NOT_SPA:
            raise HTTPException(404, "Not found")
        parts = [p for p in full_path.split("/") if p]
        if any(p.startswith(".") or p in ("..",) for p in parts) or full_path.endswith(".map") or "\\" in full_path:
            raise HTTPException(404, "Not found")
        target = (dist / full_path).resolve()
        try:
            target.relative_to(dist)
        except ValueError:
            raise HTTPException(404, "Not found")
        if target.is_file() and not target.is_symlink():
            # Vite's content-hashed bundle files sit directly in assets/; anything deeper (e.g. assets/team/
            # photos) keeps a stable name and must be revalidated.
            cache = ("public, max-age=31536000, immutable" if len(parts) == 2 and parts[0] == "assets"
                     else "no-cache")
            if target.name == "index.html":
                cache = "no-store"
            return FileResponse(target, headers={"Cache-Control": cache})
        if parts and parts[0] == "assets" or "." in (parts[-1] if parts else ""):
            raise HTTPException(404, "Not found")     # a missing file, not an app route
        return _index()

    logger.info("Serving the built frontend from %s", dist)
    return True
