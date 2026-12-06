"""Real Google Chrome: persistence across tasks and backend restarts (skipped if Chrome is absent)."""
import asyncio
import os

import pytest

from app.services.browser_session import ChromeLauncher, PersistentBrowserSessionManager
from app.services.chrome_profiles import ChromeProfileInfo, ProfileAuthorizationStore
from app.services.browser.actions import ActionError, BrowserActionExecutor, parse_action
from app.services.browser.inspector import inspect_page

EXE = ChromeLauncher().find_executable()
pytestmark = [pytest.mark.realtime, pytest.mark.skipif(EXE is None, reason="Google Chrome not installed")]
PROFILE = ChromeProfileInfo("Default", "Test", "", "unused")


class HeadlessLauncher(ChromeLauncher):
    """CI machines have no display; the real app launches a normal visible window."""

    def launch(self, executable, user_data_dir, extra_args=None):
        extra = ["--headless=new"]
        if getattr(os, "geteuid", lambda: -1)() == 0:
            extra.append("--no-sandbox")
        return super().launch(executable, user_data_dir, extra)


def _manager(tmp_path, store):
    return PersistentBrowserSessionManager(default_mode="managed",
        authorizations=store, launcher=HeadlessLauncher(), data_dir=tmp_path / "data",
        profile_lookup=lambda pid: PROFILE, transport="tcp", egress_proxy=False,
    )


async def test_chrome_survives_tasks_and_backend_restart(tmp_path):
    store = ProfileAuthorizationStore(tmp_path / "auth.json")
    store.authorize("u1", PROFILE)
    mgr = _manager(tmp_path, store)
    try:
        # Task 1
        page = await mgr.page_for_session("s1", "u1")
        await page.set_content("<title>Task one</title><h1 id=h>first task page</h1><button>Go</button>")
        snap = await inspect_page(page)
        assert "first task page" in snap.text and snap.elements[0].role == "button"
        executor = BrowserActionExecutor()
        res = await executor.execute(parse_action({"action": "read"}), page)
        assert "first task page" in res.text
        with pytest.raises(ActionError, match="scheme"):
            await executor.execute(parse_action({"action": "navigate", "url": "javascript:alert(1)"}), page)
        # Task 2 reuses the same tab and session; a second tab stays alongside
        assert await mgr.page_for_session("s1", "u1") is page
        await mgr.new_tab("s1", "u1")
        status = await mgr.status("u1")
        assert status.connected and status.tabs >= 2 and status.launched_by_directact

        # Backend restart: drop CDP; Chrome must keep running with its tabs
        port = status.port
        await mgr.detach_all()
        assert await PersistentBrowserSessionManager.endpoint_alive(port)
        mgr2 = _manager(tmp_path, store)
        status2 = await mgr2.connect("u1")
        assert status2.port == port and not status2.launched_by_directact
        titles = [await p.title() for p in mgr2._connections[mgr2._key("u1", "Default")].context.pages]
        assert "Task one" in titles
    finally:
        closer = locals().get("mgr2") or mgr
        if not closer._connections:
            await closer.connect("u1")
        assert await closer.close_browser("u1")            # explicit close at the end of the test
        await closer.detach_all()
    for _ in range(40):
        if not await PersistentBrowserSessionManager.endpoint_alive(port):
            break
        await asyncio.sleep(0.25)
    assert not await PersistentBrowserSessionManager.endpoint_alive(port)
