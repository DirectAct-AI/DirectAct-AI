"""CONNECT_TO_AUTHORIZED_EXISTING_CHROME with fake Chrome/Playwright (no real browser).

Covers: no silent Guest/temporary fallback, endpoint verification, profile identity,
multi-account ownership, tab scoping in the user's own Chrome, and never quitting it.
"""
import pytest

from app.core.config import settings
from app.services.browser_session import (
    BrowserErrorCode, BrowserSessionError, ConnectionMode, PersistentBrowserSessionManager,
    assert_not_default_user_data_dir, read_devtools_active_port,
)
from app.services.chrome_profiles import ChromeProfileInfo, ProfileAuthorizationStore

WORK = ChromeProfileInfo("Profile 2", "Work", "w@x", "p")
HOME = ChromeProfileInfo("Default", "Home", "h@x", "p")


class FakePage:
    def __init__(self, ctx, url="about:blank", tid="t"):
        self.url, self.closed, self._ctx, self.tid = url, False, ctx, tid

    @property
    def context(self):
        return self._ctx

    def is_closed(self):
        return self.closed

    async def close(self):
        raise AssertionError("page.close() called on the user's Chrome")


class FakeContext:
    def __init__(self):
        self.pages = [FakePage(self, "https://mail.example/inbox", "user-1")]   # the user's own tab

    async def new_page(self):
        p = FakePage(self, "about:blank", f"agent-{len(self.pages)}")
        self.pages.append(p)
        return p

    async def close(self):
        raise AssertionError("context.close() called on the user's Chrome")


class FakeCDP:
    def __init__(self, browser):
        self.browser = browser

    async def send(self, method, params=None):
        self.browser.calls.append(method)
        if method == "Browser.close":
            raise AssertionError("Browser.close sent to the user's Chrome")
        if method == "Target.getBrowserContexts":
            return {"browserContextIds": [], "defaultBrowserContextId": "CTX"}
        return {}


class FakeBrowser:
    version = "158.0.0.0"

    def __init__(self, contexts=True):
        self.contexts = [FakeContext()] if contexts else []
        self.connected = True
        self.calls = []
        self.disconnects = 0

    def is_connected(self):
        return self.connected

    async def close(self):          # Playwright: disconnect only, for a connected (not launched) browser
        self.disconnects += 1
        self.connected = False

    async def new_browser_cdp_session(self):
        return FakeCDP(self)

    async def new_context(self):
        raise AssertionError("a fresh (incognito-like) context must never be created")


class FakePlaywright:
    def __init__(self):
        self.endpoints = []
        self.fail = None
        self.contexts = True
        outer = self

        class _Chromium:
            async def connect_over_cdp(self, endpoint, timeout=None):
                if outer.fail:
                    raise outer.fail
                b = FakeBrowser(outer.contexts)
                outer.endpoints.append((endpoint, b))
                return b

            async def launch_persistent_context(self, *a, **k):
                raise AssertionError("existing mode must never launch Chrome")

        self.chromium = _Chromium()

    async def stop(self):
        pass


class NoLaunch:
    launches = []

    def find_executable(self):
        return "/usr/bin/chrome"

    def launch(self, *a, **k):
        raise AssertionError("existing mode must never launch Chrome")


@pytest.fixture
def env(tmp_path, monkeypatch):
    store = ProfileAuthorizationStore(tmp_path / "auth.json")
    pw = FakePlaywright()
    chrome_dir = tmp_path / "User Data"
    chrome_dir.mkdir()
    state = {"open": set(), "verify": (True, 4321, "C:/chrome.exe", "verified"), "active_profile": "Profile 2"}

    async def factory():
        return pw

    def make(default_mode=None):
        mgr = PersistentBrowserSessionManager(
            authorizations=store, launcher=NoLaunch(), playwright_factory=factory,
            data_dir=tmp_path / "data", default_mode=default_mode,
            profile_lookup=lambda pid: {"Profile 2": WORK, "Default": HOME}.get(pid),
            transport="pipe", egress_proxy=False, chrome_data_dir=chrome_dir,
            endpoint_verifier=lambda port: state["verify"],
            port_probe=lambda port: port in state["open"],
        )

        async def identify(browser, cdp, root):
            return state["active_profile"]
        monkeypatch.setattr(mgr, "_identify_default_profile", identify)
        return mgr

    def enable_debugging(port=9333):
        (chrome_dir / "DevToolsActivePort").write_text(f"{port}\n/devtools/browser/abc-123")
        state["open"].add(port)

    return make, store, pw, chrome_dir, state, enable_debugging


def test_existing_chrome_is_the_default_mode(env):
    make, *_ = env
    assert settings.browser_default_mode == "existing"
    assert make().default_mode == ConnectionMode.EXISTING


async def test_no_guest_or_temporary_fallback_when_debugging_is_off(env):
    """Test 3: connection unavailable → clear error; nothing launched, no fresh context."""
    make, store, pw, chrome_dir, state, _ = env
    mgr = make()
    store.authorize("u1", WORK)
    with pytest.raises(BrowserSessionError) as e:
        await mgr.connect("u1")
    assert e.value.code == BrowserErrorCode.EXISTING_DEBUGGING_DISABLED
    assert "chrome://inspect/#remote-debugging" in e.value.user_message
    assert pw.endpoints == []                                       # no connection attempted
    assert not list((chrome_dir.parent / "data").glob("**/*"))      # no temporary profile folder created
    # stale DevToolsActivePort with nothing listening is treated the same way
    (chrome_dir / "DevToolsActivePort").write_text("9444\n/devtools/browser/old")
    with pytest.raises(BrowserSessionError) as e:
        await mgr.connect("u1")
    assert e.value.code == BrowserErrorCode.EXISTING_DEBUGGING_DISABLED and pw.endpoints == []
    assert store.existing_chrome_owner() is None


async def test_connects_to_the_real_profile_over_loopback_ws_and_records_status(env):
    """Test 1: existing Chrome + authorized profile identified; never Guest."""
    make, store, pw, chrome_dir, state, enable = env
    mgr = make()
    store.authorize("u1", WORK)
    enable()
    status = await mgr.connect("u1")
    assert pw.endpoints[0][0] == "ws://127.0.0.1:9333/devtools/browser/abc-123"
    assert status.connected and status.connection_mode == "existing" and not status.launched_by_directact
    assert status.profile_id == "Profile 2" and status.chrome_pid == 4321 and status.browser_version
    public = status.as_dict()
    assert "port" not in public and "managed_profile_dir" not in public
    record = (mgr._data_dir / "connection-status" / f"{mgr._user_slug('u1')}.json").read_text()
    assert '"connection_type": "existing"' in record and "cookie" not in record.lower()
    assert store.existing_chrome_owner() == "u1"


async def test_untrusted_endpoint_is_refused(env):
    make, store, pw, chrome_dir, state, enable = env
    mgr = make()
    store.authorize("u1", WORK)
    enable()
    state["verify"] = (False, 99, "C:/evil.exe", "the endpoint belongs to evil.exe, not Google Chrome")
    with pytest.raises(BrowserSessionError) as e:
        await mgr.connect("u1")
    assert e.value.code == BrowserErrorCode.ENDPOINT_UNTRUSTED and pw.endpoints == []


async def test_wrong_profile_in_running_chrome_is_reported_not_used(env):
    make, store, pw, chrome_dir, state, enable = env
    mgr = make()
    store.authorize("u1", WORK)
    enable()
    state["active_profile"] = "Default"          # Chrome's new tabs would open in another profile
    with pytest.raises(BrowserSessionError) as e:
        await mgr.connect("u1")
    assert e.value.code == BrowserErrorCode.PROFILE_NOT_OPEN
    assert pw.endpoints[0][1].disconnects == 1 and store.existing_chrome_owner() is None


async def test_consent_denied_or_timed_out_is_explained(env):
    make, store, pw, chrome_dir, state, enable = env
    mgr = make()
    store.authorize("u1", WORK)
    enable()
    pw.fail = TimeoutError("Timeout 90000ms exceeded")
    with pytest.raises(BrowserSessionError) as e:
        await mgr.connect("u1")
    assert e.value.code == BrowserErrorCode.CONSENT_NOT_GRANTED and "click Allow" in e.value.user_message
    assert store.existing_chrome_owner() is None


async def test_never_creates_a_fresh_context(env):
    make, store, pw, chrome_dir, state, enable = env
    mgr = make()
    store.authorize("u1", WORK)
    enable()
    pw.contexts = False
    with pytest.raises(BrowserSessionError) as e:
        await mgr.connect("u1")
    assert e.value.code == BrowserErrorCode.CONNECT_FAILED


async def test_agent_uses_its_own_tab_and_never_sees_the_users_tabs(env):
    make, store, pw, chrome_dir, state, enable = env
    mgr = make()
    store.authorize("u1", WORK)
    enable()
    page = await mgr.page_for_session("s1", "u1")
    ctx = page.context
    user_tab = ctx.pages[0]
    assert page is not user_tab and page.url == "about:blank"
    assert await mgr.page_for_session("s1", "u1") is page                # reused across tasks
    assert mgr.tabs_for_page(page) == [page] and user_tab not in mgr.list_tabs("s1")
    extra = await mgr.new_tab("s1", "u1")
    assert mgr.tabs_for_page(page) == [page, extra]
    assert (await mgr.status("u1")).tabs == 2                            # only Direct Act's tabs counted


async def test_close_only_disconnects_and_never_quits_the_users_chrome(env):
    make, store, pw, chrome_dir, state, enable = env
    mgr = make()
    store.authorize("u1", WORK)
    enable()
    await mgr.page_for_session("s1", "u1")
    browser = pw.endpoints[0][1]
    assert await mgr.close_browser("u1") is True
    assert "Browser.close" not in browser.calls and browser.disconnects == 1
    assert store.existing_chrome_owner() is None


async def test_restart_reconnects_same_account_to_same_chrome(env):
    """Test 5 (fake): backend restart keeps ownership; the same account re-attaches."""
    make, store, pw, chrome_dir, state, enable = env
    mgr = make()
    store.authorize("u1", WORK)
    enable()
    await mgr.connect("u1")
    await mgr.detach_all()
    assert store.existing_chrome_owner() == "u1"
    mgr2 = make()
    status = await mgr2.connect("u1")
    assert status.connected and len(pw.endpoints) == 2 and pw.endpoints[1][0] == pw.endpoints[0][0]


async def test_second_account_cannot_take_over_the_users_chrome(env):
    """Test 4: another Direct Act account never reaches the first account's signed-in Chrome."""
    make, store, pw, chrome_dir, state, enable = env
    mgr = make()
    store.authorize("u1", WORK)
    store.authorize("u2", WORK)
    enable()
    await mgr.connect("u1")
    with pytest.raises(BrowserSessionError) as e:
        await mgr.connect("u2")
    assert e.value.code == BrowserErrorCode.PROFILE_CONFLICT and len(pw.endpoints) == 1
    assert mgr.existing_chrome_state("u2")["owner_is_other_account"] is True
    # also after a backend restart (ownership is persisted)
    await mgr.detach_all()
    with pytest.raises(BrowserSessionError) as e:
        await make().connect("u2")
    assert e.value.code == BrowserErrorCode.PROFILE_CONFLICT
    # once u1 explicitly disconnects, u2 may connect after authorizing
    await make().release_existing("u1")
    assert (await make().connect("u2")).connected


async def test_profile_switch_requires_authorization(env):
    make, store, pw, chrome_dir, state, enable = env
    mgr = make()
    store.authorize("u1", WORK)
    enable()
    with pytest.raises(PermissionError):
        store.set_active("u1", "Default")                 # not authorized yet
    store.authorize("u1", HOME)                           # explicit authorization makes it active
    state["active_profile"] = "Default"
    assert (await mgr.connect("u1")).profile_id == "Default"


async def test_managed_mode_is_explicit_and_test_mode_is_refused(env, monkeypatch):
    make, store, pw, chrome_dir, state, enable = env
    mgr = make()
    assert mgr.set_mode("u1", "managed") == ConnectionMode.MANAGED
    assert mgr.mode_for("u1") == ConnectionMode.MANAGED and mgr.mode_for("u2") == ConnectionMode.EXISTING
    with pytest.raises(BrowserSessionError) as e:
        mgr.set_mode("u1", "test_isolated")
    assert e.value.code == BrowserErrorCode.MODE_NOT_ALLOWED
    assert mgr.mode_for("u1") == ConnectionMode.MANAGED


def test_debugging_switches_never_target_the_default_chrome_folder(env, monkeypatch):
    """Chrome 136+: Direct Act never launches Chrome with debugging flags on the user's own folder."""
    make, store, pw, chrome_dir, state, enable = env
    from app.services import browser_session as bs
    monkeypatch.setattr(bs, "chrome_user_data_dir", lambda: chrome_dir)
    with pytest.raises(BrowserSessionError) as e:
        assert_not_default_user_data_dir(chrome_dir)
    assert e.value.code == BrowserErrorCode.MODE_NOT_ALLOWED
    with pytest.raises(BrowserSessionError):
        assert_not_default_user_data_dir(chrome_dir / "Default")
    assert_not_default_user_data_dir(chrome_dir.parent / "data" / "chrome-profiles-v2" / "x")
    with pytest.raises(BrowserSessionError):
        make().chrome_args(chrome_dir, None)


def test_devtools_active_port_parsing(tmp_path):
    assert read_devtools_active_port(tmp_path) is None
    (tmp_path / "DevToolsActivePort").write_text("9222\n/devtools/browser/x")
    assert read_devtools_active_port(tmp_path) == (9222, "/devtools/browser/x")
    (tmp_path / "DevToolsActivePort").write_text("70000\n/devtools/browser/x")
    assert read_devtools_active_port(tmp_path) is None
    (tmp_path / "DevToolsActivePort").write_text("9222\n/json/evil")
    assert read_devtools_active_port(tmp_path) is None
