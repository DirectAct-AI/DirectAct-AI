"""Persistent Browser Session Manager with fake Chrome/Playwright (no real browser)."""
import pytest

from app.services.browser_session import (
    BrowserErrorCode, BrowserSessionError, PersistentBrowserSessionManager,
)
from app.services.chrome_profiles import ChromeProfileInfo, ProfileAuthorizationStore

PROFILE = ChromeProfileInfo("Profile 2", "Work", "w@x", "p")


class FakePage:
    def __init__(self, url="about:blank"):
        self.url = url
        self.closed = False

    def is_closed(self):
        return self.closed

    async def close(self):  # must never be called by the manager
        raise AssertionError("page.close() called")


class FakeContext:
    def __init__(self):
        self.pages = [FakePage()]

    async def new_page(self):
        p = FakePage()
        self.pages.append(p)
        return p

    async def close(self):
        raise AssertionError("context.close() called")


class FakeCDPSession:
    def __init__(self, browser):
        self.browser = browser

    async def send(self, method):
        self.browser.cdp_calls.append(method)


class FakeBrowser:
    def __init__(self):
        self.contexts = [FakeContext()]
        self.connected = True
        self.cdp_calls = []

    def is_connected(self):
        return self.connected

    async def close(self):
        raise AssertionError("browser.close() called")

    async def new_browser_cdp_session(self):
        return FakeCDPSession(self)


class FakePlaywright:
    def __init__(self):
        self.browsers = []
        self.stopped = False
        outer = self

        class _Chromium:
            async def connect_over_cdp(self, endpoint):
                b = FakeBrowser()
                outer.browsers.append((endpoint, b))
                return b

        self.chromium = _Chromium()

    async def stop(self):
        self.stopped = True


class FakeLauncher:
    def __init__(self, exe="/usr/bin/chrome", port=9555):
        self.exe = exe
        self.port = port
        self.launches = []

    def find_executable(self):
        return self.exe

    def launch(self, executable, user_data_dir, extra_args=None):
        self.launches.append(str(user_data_dir))
        (user_data_dir / "DevToolsActivePort").write_text(f"{self.port}\n/devtools/browser/x")
        return 4242


@pytest.fixture
def env(tmp_path, monkeypatch):
    store = ProfileAuthorizationStore(tmp_path / "auth.json")
    pw = FakePlaywright()
    launcher = FakeLauncher()
    alive = {"ports": set()}

    async def fake_alive(port):
        return port in alive["ports"]

    async def factory():
        return pw

    mgr = PersistentBrowserSessionManager(default_mode="managed",
        authorizations=store, launcher=launcher, playwright_factory=factory,
        data_dir=tmp_path / "data", profile_lookup=lambda pid: PROFILE if pid == "Profile 2" else None,
        transport="tcp", egress_proxy=False,  # unit tests of the TCP attach path (pipe mode: test_browser_pipe_proxy.py)
    )
    monkeypatch.setattr(mgr, "endpoint_alive", fake_alive)
    orig_launch = launcher.launch

    def launch_and_listen(executable, user_data_dir, extra_args=None):
        alive["ports"].add(launcher.port)
        return orig_launch(executable, user_data_dir, extra_args)

    launcher.launch = launch_and_listen
    return mgr, store, pw, launcher, alive


async def test_requires_selected_and_authorized_profile(env):
    mgr, store, *_ = env
    with pytest.raises(BrowserSessionError) as e:
        await mgr.connect("u1")
    assert e.value.code == BrowserErrorCode.NO_PROFILE_SELECTED
    with pytest.raises(BrowserSessionError) as e:
        await mgr.connect("u1", "Profile 2")
    assert e.value.code == BrowserErrorCode.PROFILE_NOT_AUTHORIZED
    store.authorize("u1", ChromeProfileInfo("Gone", "Gone", "", ""))
    with pytest.raises(BrowserSessionError) as e:
        await mgr.connect("u1")
    assert e.value.code == BrowserErrorCode.PROFILE_NOT_FOUND


async def test_launches_once_and_reuses_session_and_tab_across_tasks(env):
    mgr, store, pw, launcher, _ = env
    store.authorize("u1", PROFILE)
    status = await mgr.connect("u1")
    assert status.connected and status.launched_by_directact and status.port == 9555
    assert launcher.launches == [str(mgr.managed_profile_dir("Profile 2", "u1"))]
    assert pw.browsers[0][0] == "http://127.0.0.1:9555"
    page_task1 = await mgr.page_for_session("s1", "u1")
    page_task2 = await mgr.page_for_session("s1", "u1")
    assert page_task1 is page_task2                       # same tab, consecutive tasks
    other = await mgr.page_for_session("s2", "u1")
    assert other is not page_task1                        # each chat session has its own tab
    assert len(launcher.launches) == 1 and len(pw.browsers) == 1


async def test_attaches_to_running_chrome_without_launching(env):
    mgr, store, pw, launcher, alive = env
    store.authorize("u1", PROFILE)
    d = mgr.managed_profile_dir("Profile 2", "u1")
    d.mkdir(parents=True)
    (d / "DevToolsActivePort").write_text("9777\n/devtools/browser/y")
    (d / "lockfile").write_text("")                       # Chrome owns the dir …
    alive["ports"].add(9777)                              # … and DevTools answers
    status = await mgr.connect("u1")
    assert status.port == 9777 and not status.launched_by_directact and launcher.launches == []


async def test_locked_profile_without_devtools_is_reported_never_killed(env):
    mgr, store, pw, launcher, _ = env
    store.authorize("u1", PROFILE)
    d = mgr.managed_profile_dir("Profile 2", "u1")
    d.mkdir(parents=True)
    (d / "lockfile").write_text("")                       # in use by a non-debuggable Chrome
    with pytest.raises(BrowserSessionError) as e:
        await mgr.connect("u1")
    assert e.value.code == BrowserErrorCode.PROFILE_IN_USE and "never closes" in e.value.user_message
    assert launcher.launches == [] and pw.browsers == []


async def test_chrome_not_found(env):
    mgr, store, pw, launcher, _ = env
    store.authorize("u1", PROFILE)
    launcher.exe = None
    with pytest.raises(BrowserSessionError) as e:
        await mgr.connect("u1")
    assert e.value.code == BrowserErrorCode.CHROME_NOT_FOUND


async def test_reconnects_after_lost_connection_and_replaces_closed_tab(env):
    mgr, store, pw, launcher, _ = env
    store.authorize("u1", PROFILE)
    page = await mgr.page_for_session("s1", "u1")
    pw.browsers[0][1].connected = False                   # CDP link dropped (Chrome still running)
    page.closed = True                                    # user closed the agent tab
    page2 = await mgr.page_for_session("s1", "u1")
    assert page2 is not page and len(pw.browsers) == 2 and len(launcher.launches) == 1


async def test_shutdown_detaches_without_closing_and_close_is_explicit(env):
    mgr, store, pw, launcher, _ = env
    store.authorize("u1", PROFILE)
    await mgr.page_for_session("s1", "u1")
    browser = pw.browsers[0][1]
    mgr.forget_session("s1")
    await mgr.detach_all()                                 # app shutdown
    assert pw.stopped and browser.cdp_calls == []          # no close of any kind
    await mgr.connect("u1")
    browser2 = pw.browsers[-1][1]
    assert await mgr.close_browser("u1") is True           # explicit user request
    assert browser2.cdp_calls == ["Browser.close"]
    assert await mgr.close_browser("u1") is False


async def test_accounts_never_share_a_chrome_profile_session(env):
    """SEC F-01: two Direct Act accounts authorizing the same Chrome profile get separate
    user-data dirs, separate CDP connections and separate tabs."""
    mgr, store, pw, launcher, _ = env
    store.authorize("u1", PROFILE)
    store.authorize("u2", PROFILE)
    s1 = await mgr.connect("u1")
    s2 = await mgr.connect("u2")
    d1, d2 = mgr.managed_profile_dir("Profile 2", "u1"), mgr.managed_profile_dir("Profile 2", "u2")
    assert d1 != d2 and launcher.launches == [str(d1), str(d2)]
    assert s1.managed_profile_dir == str(d1) and s2.managed_profile_dir == str(d2)
    p1 = await mgr.page_for_session("s1", "u1")
    p2 = await mgr.page_for_session("s2", "u2")
    assert p1 is not p2 and len(pw.browsers) == 2
    assert (await mgr.status("u2")).managed_profile_dir == str(d2)
    # closing u2's browser never touches u1's connection
    assert mgr._key("u1", "Profile 2") in mgr._connections


async def test_legacy_profile_dir_adopted_only_by_its_single_owner(env):
    mgr, store, pw, launcher, _ = env
    legacy = mgr.managed_profile_dir("Profile 2")
    legacy.mkdir(parents=True)
    (legacy / "marker").write_text("signed-in state")
    store.authorize("u1", PROFILE)
    store.authorize("u2", PROFILE)
    await mgr.connect("u1")                           # two owners → legacy dir stays put
    assert (legacy / "marker").exists() and not (mgr.managed_profile_dir("Profile 2", "u1") / "marker").exists()
    store.revoke("u2", "Profile 2")
    mgr2_dir = mgr.managed_profile_dir("Profile 2", "u3")
    store.authorize("u3", PROFILE)
    store.revoke("u1", "Profile 2")                   # u3 is now the only owner
    await mgr.connect("u3")
    assert (mgr2_dir / "marker").read_text() == "signed-in state" and not legacy.exists()
