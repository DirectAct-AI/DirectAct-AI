"""SEC-22/23 on REAL Chrome: CDP over a private pipe + DNS-pinning egress proxy.

Everything runs against local HTTP servers on 127.0.0.1 and a mock DNS resolver; no
external system is contacted. Skipped when Chrome is not installed.
"""
import asyncio
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.core.config import settings
from app.services.browser import egress_proxy
from app.services.browser.actions import ActionError, BrowserActionExecutor, parse_action
from app.services.browser_session import ChromeLauncher, PersistentBrowserSessionManager
from app.services.chrome_profiles import ChromeProfileInfo, ProfileAuthorizationStore
from tests.pdf_fixture import make_pdf

EXE = ChromeLauncher().find_executable()
pytestmark = [pytest.mark.realtime, pytest.mark.skipif(EXE is None, reason="Google Chrome not installed")]
PROFILE = ChromeProfileInfo("Default", "Test", "", "unused")


def _server(routes):
    hits = []

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            route = routes.get(self.path.split("?")[0])
            if route is None:
                self.send_response(404); self.end_headers(); return
            status, headers, body = route
            self.send_response(status)
            for k, v in headers.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, hits


@pytest.fixture
def servers():
    secret, secret_hits = _server({"/": (200, {"Content-Type": "text/html"}, b"<title>Router</title>INTERNAL SECRET"),
                                   "/doc.pdf": (200, {"Content-Type": "application/pdf"}, make_pdf(["secret doc"]))})
    sp = secret.server_port
    page_routes = {
        "/": (200, {"Content-Type": "text/html"}, b"<title>Allowed</title><p>hello</p>"),
        "/embed": (200, {"Content-Type": "text/html"},
                   f"<title>Embed</title><iframe src='http://127.0.0.1:{sp}/'></iframe>"
                   f"<img src='http://127.0.0.1:{sp}/img.png'>"
                   f"<script>fetch('http://127.0.0.1:{sp}/fetch').catch(()=>{{}})</script>".encode()),
        "/redirect": (302, {"Location": f"http://127.0.0.1:{sp}/"}, b""),
        "/doc.pdf": (200, {"Content-Type": "application/pdf"}, make_pdf(["allowed document text"])),
    }
    allowed, _ = _server(page_routes)
    yield allowed.server_port, sp, secret_hits
    allowed.shutdown()
    secret.shutdown()


@pytest.fixture
async def mgr(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "browser_headless", True)
    if getattr(os, "geteuid", lambda: -1)() == 0:   # CI container runs as root; the real app never disables the sandbox
        monkeypatch.setattr(settings, "browser_extra_args", "--no-sandbox")
    store = ProfileAuthorizationStore(tmp_path / "auth.json")
    store.authorize("u1", PROFILE)
    m = PersistentBrowserSessionManager(authorizations=store, launcher=ChromeLauncher(), data_dir=tmp_path / "data", default_mode="managed",
                                        profile_lookup=lambda pid: PROFILE, transport="pipe", egress_proxy=True)
    yield m
    for key, conn in list(m._connections.items()):    # test teardown only
        try:
            await conn.context.close()
        except Exception:
            pass
    if m._playwright is not None:
        await m._playwright.stop()


async def _goto(page, url):
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=15000)
    except Exception:
        pass
    return await page.content()


async def test_pipe_transport_opens_no_debugging_port(mgr):
    page = await mgr.page_for_session("s1", "u1")
    conn = next(iter(mgr._connections.values()))
    assert conn.transport == "pipe" and conn.port == 0
    assert not (conn.user_data_dir / "DevToolsActivePort").exists()
    args = mgr.chrome_args(conn.user_data_dir, conn.proxy)
    assert "--remote-debugging-pipe" in args and not any(a.startswith("--remote-debugging-port") for a in args)
    forbidden = {"--disable-web-security", "--password-store=basic", "--enable-automation", "--disable-extensions",
                 "--disable-popup-blocking"} | (set() if settings.browser_extra_args else {"--no-sandbox"})
    assert not forbidden & set(args)
    assert any(a.startswith("--proxy-server=http://127.0.0.1:") for a in args) and "--proxy-bypass-list=<-loopback>" in args
    status = (await mgr.status("u1")).as_dict()
    assert "port" not in status and "managed_profile_dir" not in status
    assert page is not None


async def test_unapproved_private_address_blocked_at_network_layer(mgr, servers):
    allowed, secret, secret_hits = servers
    page = await mgr.page_for_session("s1", "u1")
    html = await _goto(page, f"http://127.0.0.1:{secret}/")
    assert "Blocked by Direct Act" in html and "INTERNAL SECRET" not in html
    assert secret_hits == []
    proxy = egress_proxy.proxy_for(page.context)
    proxy.grant("127.0.0.1", secret, "task:t1")
    assert "INTERNAL SECRET" in await _goto(page, f"http://127.0.0.1:{secret}/")
    proxy.revoke("task:t1")
    assert "Blocked by Direct Act" in await _goto(page, f"http://127.0.0.1:{secret}/")


async def test_subresources_and_redirects_cannot_reach_unapproved_service(mgr, servers):
    allowed, secret, secret_hits = servers
    page = await mgr.page_for_session("s1", "u1")
    egress_proxy.proxy_for(page.context).grant("127.0.0.1", allowed, "task:t1")   # only the page's own port
    await _goto(page, f"http://127.0.0.1:{allowed}/embed")
    await asyncio.sleep(1.0)
    html = await _goto(page, f"http://127.0.0.1:{allowed}/redirect")
    assert "INTERNAL SECRET" not in html
    assert secret_hits == []                     # iframe, image, fetch and redirect never reached it


async def test_dns_rebinding_name_is_pinned_and_blocked(mgr, servers):
    allowed, secret, secret_hits = servers
    page = await mgr.page_for_session("s1", "u1")
    proxy = egress_proxy.proxy_for(page.context)
    answers = iter([["93.184.216.34"]] + [["127.0.0.1"]] * 10)

    async def rebinding(host, port):
        return next(answers) if host == "rebind.test" else []
    proxy.resolver = rebinding
    assert (await proxy.decide("rebind.test", secret)).address == "93.184.216.34"   # the "check" lookup
    html = await _goto(page, f"http://rebind.test:{secret}/")                       # the "use" lookup rebinds
    assert "INTERNAL SECRET" not in html and secret_hits == []


async def test_documents_load_inside_chrome_through_the_proxy(mgr, servers):
    allowed, secret, secret_hits = servers
    page = await mgr.page_for_session("s1", "u1")
    proxy = egress_proxy.proxy_for(page.context)
    proxy.grant("127.0.0.1", allowed, "task:t1")
    ex = BrowserActionExecutor()
    named = ("127.0.0.1",)    # even when the host is named, only the granted port gets through the proxy
    res = await ex.execute(parse_action({"action": "read_document", "url": f"http://127.0.0.1:{allowed}/doc.pdf"}), page,
                           intended_hosts=named)
    assert "allowed document text" in (res.text or "")
    with pytest.raises(ActionError) as e:
        await ex.execute(parse_action({"action": "read_document", "url": f"http://127.0.0.1:{secret}/doc.pdf"}), page,
                         intended_hosts=named)
    assert "BLOCKED" in str(e.value.kind).upper() or "policy" in str(e.value).lower()
    assert secret_hits == []


async def test_quota_limits_chrome_windows_per_user(mgr, monkeypatch):
    from app.services.browser_session import BrowserSessionError
    monkeypatch.setattr(settings, "max_chrome_per_user", 1)
    await mgr.page_for_session("s1", "u1")
    with pytest.raises(BrowserSessionError):
        mgr._enforce_quota("u1")
