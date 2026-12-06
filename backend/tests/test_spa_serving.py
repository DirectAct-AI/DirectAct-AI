"""SEC-25: the backend serves the production build; no dev server, no source maps, no traversal."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.security_headers import SecurityHeadersMiddleware
from app.core.spa import mount_spa


def _app(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>Direct Act</title><div id=root></div>")
    (dist / "assets" / "index-abc123.js").write_text("console.log(1)")
    (dist / "assets" / "index-abc123.js.map").write_text("{}")
    (dist / ".env").write_text("SECRET=1")
    (dist / "theme-init.js").write_text("void 0")
    (tmp_path / "outside.txt").write_text("private")
    app = FastAPI()
    app.add_middleware(SecurityHeadersMiddleware)

    @app.get("/api/v1/health")
    async def health():
        return {"ok": True}
    assert mount_spa(app, dist)
    return TestClient(app)


def test_index_and_client_routes(tmp_path):
    c = _app(tmp_path)
    for path in ("/", "/dashboard", "/settings/account", "/w/abc"):
        r = c.get(path)
        assert r.status_code == 200 and "<div id=root>" in r.text, path
        assert r.headers["cache-control"] == "no-store"
        csp = r.headers["content-security-policy"]
        assert "script-src 'self'" in csp and "frame-ancestors 'none'" in csp and "unsafe-eval" not in csp
        assert r.headers["x-frame-options"] == "DENY"


def test_hashed_assets_are_immutable_other_files_revalidated(tmp_path):
    c = _app(tmp_path)
    r = c.get("/assets/index-abc123.js")
    assert r.status_code == 200 and "immutable" in r.headers["cache-control"]
    assert c.get("/theme-init.js").headers["cache-control"] == "no-cache"


def test_refuses_maps_dotfiles_traversal_and_missing_assets(tmp_path):
    c = _app(tmp_path)
    for path in ("/assets/index-abc123.js.map", "/.env", "/assets/../.env", "/%2e%2e/outside.txt",
                 "/..%2foutside.txt", "/assets/missing.js", "/favicon-missing.png"):
        r = c.get(path)
        assert r.status_code == 404, (path, r.status_code)
        assert "SECRET" not in r.text and "private" not in r.text


def test_api_paths_never_fall_back_to_the_app(tmp_path):
    c = _app(tmp_path)
    assert c.get("/api/v1/health").json() == {"ok": True}
    for path in ("/api/v1/nope", "/api", "/ws/x"):
        r = c.get(path)
        assert r.status_code == 404 and "<div id=root>" not in r.text, path


def test_missing_build_is_reported_not_served(tmp_path):
    app = FastAPI()
    assert mount_spa(app, tmp_path / "nothing") is False
