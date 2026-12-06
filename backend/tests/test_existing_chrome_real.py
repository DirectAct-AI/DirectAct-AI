"""Real Google Chrome: Direct Act attaches to an ALREADY-RUNNING, signed-in Chrome and reuses its session.

The "user's Chrome" here is a dedicated test profile folder started by the test itself (a stand-in
for the person's everyday Chrome; tests never touch the real profile). It exposes the same
DevToolsActivePort endpoint Chrome writes after the user enables remote debugging at
chrome://inspect/#remote-debugging — only Chrome's own Allow dialog is not part of this test.

The site login is performed by that Chrome itself (like a person signing in). The test never
reads, exports or inspects cookies: it checks what the website shows.
"""
import asyncio
import http.server
import subprocess
import threading
import time
from pathlib import Path

import pytest

from app.services.browser_session import (
    BrowserErrorCode, BrowserSessionError, ChromeLauncher, PersistentBrowserSessionManager,
    loopback_port_open, read_devtools_active_port,
)
from app.services.chrome_profiles import ChromeProfileInfo, ProfileAuthorizationStore

EXE = ChromeLauncher().find_executable()
pytestmark = [pytest.mark.realtime, pytest.mark.skipif(EXE is None, reason="Google Chrome not installed")]

DEFAULT = ChromeProfileInfo("Default", "Test person", "", "")
OTHER = ChromeProfileInfo("Profile 1", "Other", "", "")


class _Site(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith("/login"):
            self.send_response(302)
            self.send_header("Set-Cookie", "session=signed-in-alice; Path=/; HttpOnly; SameSite=Lax")
            self.send_header("Location", "/")
            self.end_headers()
            return
        signed_in = "session=signed-in-alice" in (self.headers.get("Cookie") or "")
        body = ("<title>Account</title><h1>Signed in as alice</h1>" if signed_in
                else "<title>Login</title><h1>Please log in</h1><form><input type=password></form>")
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(body.encode())


@pytest.fixture
def site():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Site)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture
def users_chrome(tmp_path, site):
    """Start the stand-in 'everyday Chrome' (own folder), already signed in to the test site."""
    data = tmp_path / "User Data"
    data.mkdir()
    proc = subprocess.Popen([
        EXE, f"--user-data-dir={data}", "--remote-debugging-port=0", "--no-first-run",
        "--no-default-browser-check", "--headless=new", f"{site}/login",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(120):
        ep = read_devtools_active_port(data)
        if ep and loopback_port_open(ep[0]):
            break
        time.sleep(0.25)
    else:
        proc.kill()
        pytest.skip("Chrome did not open its DevTools endpoint")
    time.sleep(1.5)            # let the login redirect finish in the user's own tab
    yield data, proc
    proc.kill()                # test-owned Chrome only


def _manager(tmp_path, store, chrome_dir):
    return PersistentBrowserSessionManager(
        authorizations=store, data_dir=tmp_path / "directact", chrome_data_dir=chrome_dir,
        profile_lookup=lambda pid: {"Default": DEFAULT, "Profile 1": OTHER}.get(pid),
        default_mode="existing", egress_proxy=False,
    )


async def _text(page):
    return await page.evaluate("document.body.innerText")


async def test_existing_signed_in_session_is_reused_and_survives_restart(tmp_path, site, users_chrome):
    chrome_dir, proc = users_chrome
    store = ProfileAuthorizationStore(tmp_path / "auth.json")
    store.authorize("u1", DEFAULT)
    mgr = _manager(tmp_path, store, chrome_dir)

    # Test 1 — the running Chrome and its authorized profile are identified (not Guest, not a new folder)
    status = await mgr.connect("u1")
    assert status.connected and status.connection_mode == "existing" and not status.launched_by_directact
    assert status.chrome_pid is not None and status.browser_version
    conn = mgr._connections[mgr._key("u1", "Default")]
    assert conn.profile_dir == "Default" and conn.user_data_dir == chrome_dir
    assert conn.verification == "verified"                      # loopback, chrome.exe, same OS user
    assert not (tmp_path / "directact" / "chrome-profiles-v2").exists()   # no temporary/managed profile

    # Test 2 — the existing authenticated session is available without logging in again
    page = await mgr.page_for_session("s1", "u1")
    await page.goto(site + "/", wait_until="domcontentloaded")
    assert "Signed in as alice" in await _text(page)
    user_tabs = [p for p in conn.context.pages if p is not page]
    assert user_tabs and all(t not in mgr.tabs_for_page(page) for t in user_tabs)   # user's tabs stay private

    # Disconnect (the user's "Quit"): Chrome is never closed
    assert await mgr.close_browser("u1")
    await mgr.detach_all()
    assert proc.poll() is None and loopback_port_open(read_devtools_active_port(chrome_dir)[0])

    # Test 5 — restart Direct Act without terminating Chrome → same session, still signed in
    mgr2 = _manager(tmp_path, store, chrome_dir)
    status2 = await mgr2.connect("u1")
    assert status2.connected and status2.chrome_pid == status.chrome_pid
    page2 = await mgr2.page_for_session("s1", "u1")
    await page2.goto(site + "/", wait_until="domcontentloaded")
    assert "Signed in as alice" in await _text(page2)
    await mgr2.detach_all()
    assert proc.poll() is None


async def test_other_profile_and_other_account_are_refused(tmp_path, users_chrome):
    chrome_dir, proc = users_chrome
    store = ProfileAuthorizationStore(tmp_path / "auth.json")
    # Test 4 — authorized profile is not the one Chrome is running → explained, not used
    store.authorize("u1", OTHER)
    mgr = _manager(tmp_path, store, chrome_dir)
    with pytest.raises(BrowserSessionError) as e:
        await mgr.connect("u1")
    assert e.value.code == BrowserErrorCode.PROFILE_NOT_OPEN and "Default" in e.value.user_message
    # Switch with explicit authorization, then a second Direct Act account is refused
    store.authorize("u1", DEFAULT)
    assert (await mgr.connect("u1")).profile_id == "Default"
    store.authorize("u2", DEFAULT)
    with pytest.raises(BrowserSessionError) as e:
        await mgr.connect("u2")
    assert e.value.code == BrowserErrorCode.PROFILE_CONFLICT
    await mgr.detach_all()
    assert proc.poll() is None


async def test_unavailable_chrome_is_explained_and_nothing_is_launched(tmp_path):
    """Test 3 — with no consented endpoint, no Guest/temporary Chrome is started."""
    chrome_dir = tmp_path / "User Data"
    chrome_dir.mkdir()
    store = ProfileAuthorizationStore(tmp_path / "auth.json")
    store.authorize("u1", DEFAULT)
    mgr = _manager(tmp_path, store, chrome_dir)
    before = _chrome_pids()
    with pytest.raises(BrowserSessionError) as e:
        await mgr.connect("u1")
    assert e.value.code == BrowserErrorCode.EXISTING_DEBUGGING_DISABLED
    await asyncio.sleep(1)
    assert _chrome_pids() - before == set()
    assert not (tmp_path / "directact").exists() or not any((tmp_path / "directact").rglob("Preferences"))


def _chrome_pids() -> set:
    import psutil
    out = set()
    for p in psutil.process_iter(["name", "pid"]):
        if (p.info["name"] or "").lower() in ("chrome.exe", "chrome"):
            out.add(p.info["pid"])
    return out


async def test_profile_lock_conflict_never_kills_chrome(tmp_path):
    """Test 6 — a Chrome without automation access holds the profile folder: reported, never killed."""
    store = ProfileAuthorizationStore(tmp_path / "auth.json")
    store.authorize("u1", DEFAULT)
    mgr = PersistentBrowserSessionManager(
        authorizations=store, data_dir=tmp_path / "directact", default_mode="managed", egress_proxy=False,
        profile_lookup=lambda pid: DEFAULT, chrome_data_dir=tmp_path / "User Data")
    folder = mgr.managed_profile_dir("Default", "u1")
    folder.mkdir(parents=True)
    proc = subprocess.Popen([EXE, f"--user-data-dir={folder}", "--no-first-run", "--headless=new", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(80):
            if mgr.profile_locked(folder):
                break
            time.sleep(0.25)
        assert mgr.profile_locked(folder)
        with pytest.raises(BrowserSessionError) as e:
            await mgr.connect("u1")
        assert e.value.code == BrowserErrorCode.PROFILE_IN_USE and "never closes" in e.value.user_message
        assert proc.poll() is None                     # the running Chrome was left alone
    finally:
        proc.kill()
        await mgr.detach_all()


async def test_four_tab_window_reuses_the_empty_tab_and_leaves_others_alone(tmp_path, site, users_chrome):
    """The person's window has 3 tabs with content + 1 empty New Tab. Direct Act must use the
    empty tab, in the same window, and leave the other three exactly as they were."""
    chrome_dir, proc = users_chrome
    store = ProfileAuthorizationStore(tmp_path / "auth.json")
    store.authorize("u1", DEFAULT)
    mgr = _manager(tmp_path, store, chrome_dir)
    await mgr.connect("u1")
    conn = mgr._connections[mgr._key("u1", "Default")]
    cdp = await conn.browser.new_browser_cdp_session()
    # build the person's window: tab 1 already shows the signed-in site; add two more + a New Tab
    for i in (2, 3):
        await cdp.send("Target.createTarget", {"url": f"data:text/html,<title>Tab {i}</title>", "newWindow": False})
    await cdp.send("Target.createTarget", {"url": "chrome://newtab/", "newWindow": False})
    await asyncio.sleep(2)

    async def tabs():
        out = []
        for t in (await cdp.send("Target.getTargets"))["targetInfos"]:
            if t["type"] == "page":
                win = (await cdp.send("Browser.getWindowForTarget", {"targetId": t["targetId"]}))["windowId"]
                out.append((t["targetId"], t["url"], win))
        return out

    before = await tabs()
    assert len(before) == 4 and len({w for *_, w in before}) == 1
    content_before = {tid: url for tid, url, _ in before if not url.startswith("chrome://newtab")}
    newtab_id = next(tid for tid, url, _ in before if url.startswith("chrome://newtab"))

    page = await mgr.page_for_session("s1", "u1")
    assert await mgr._target_id(page) == newtab_id                     # the empty 4th tab is reused
    await page.goto(site + "/", wait_until="domcontentloaded")
    assert "Signed in as alice" in await _text(page)

    after = await tabs()
    assert len(after) == 4                                               # no extra tab, no new window
    assert len({w for *_, w in after}) == 1 and after[0][2] == before[0][2]
    assert {tid: url for tid, url, _ in after if tid != newtab_id} == content_before   # others untouched
    assert mgr.tabs_for_page(page) == [page]                             # agent sees only its own tab

    # the next task in the same chat uses the same tab; another chat gets one new tab in the same window
    assert await mgr.page_for_session("s1", "u1") is page
    other = await mgr.page_for_session("s2", "u1")
    assert other is not page
    final = await tabs()
    assert len(final) == 5 and len({w for *_, w in final}) == 1
    await mgr.detach_all()
    assert proc.poll() is None
