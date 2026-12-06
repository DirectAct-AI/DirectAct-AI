"""
Persistent Browser Session Manager
==================================
The ONE owner of the agent's Chrome connection (MASTER_REQUIREMENTS R2/R3).

How a session is obtained (Chrome >= 136 compatible, no extension, no cookie access):
  * Each authorized Chrome profile maps to a DirectAct-managed Chrome user-data
    directory  ``<browser_data_dir>/chrome-profiles/<slug>``. Chrome refuses remote
    debugging on its *default* data directory, so the user signs in once inside
    this managed profile; Chrome itself persists that session.
  * If a Chrome for that directory is already running with DevTools enabled
    (``DevToolsActivePort`` answers), we attach to it over CDP.
  * Otherwise we start real Chrome DETACHED from the backend process with
    ``--remote-debugging-port=0`` bound to 127.0.0.1 and attach over CDP.
  * If the directory is locked by a Chrome that has no DevTools endpoint we
    report PROFILE_IN_USE — we never kill, replace or bypass a running Chrome.

Lifecycle rules:
  * Tasks never close the browser, its contexts or pages.
  * App shutdown only drops the CDP connection; Chrome keeps running.
  * ``close_browser`` (explicit user request only) asks Chrome to quit via CDP.
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import platform
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

import httpx

from app.core.config import settings
from app.services.chrome_profiles import (
    ProfileAuthorizationStore, browser_data_dir, find_profile, profile_authorizations, profile_slug,
)

logger = logging.getLogger(__name__)


class BrowserErrorCode(str, Enum):
    NO_PROFILE_SELECTED = "no_profile_selected"
    PROFILE_NOT_AUTHORIZED = "profile_not_authorized"
    PROFILE_NOT_FOUND = "profile_not_found"
    PROFILE_IN_USE = "profile_in_use"
    CHROME_NOT_FOUND = "chrome_not_found"
    DEBUGGING_UNAVAILABLE = "debugging_unavailable"
    CONNECT_FAILED = "connect_failed"
    PLAYWRIGHT_UNAVAILABLE = "playwright_unavailable"


_USER_MESSAGES = {
    BrowserErrorCode.NO_PROFILE_SELECTED:
        "No Chrome profile is selected. Open the profile menu at the top, choose a Chrome profile and authorize it.",
    BrowserErrorCode.PROFILE_NOT_AUTHORIZED:
        "The selected Chrome profile is not authorized for DirectAct. Authorize it in the profile menu.",
    BrowserErrorCode.PROFILE_NOT_FOUND:
        "The selected Chrome profile no longer exists on this computer. Please choose another profile.",
    BrowserErrorCode.PROFILE_IN_USE:
        "DirectAct's Chrome window for this profile is open without automation access. Please close that "
        "Chrome window yourself (DirectAct never closes it for you), then reply Retry.",
    BrowserErrorCode.CHROME_NOT_FOUND:
        "Google Chrome was not found on this computer. Install Chrome or set CHROME_EXECUTABLE_PATH in backend/.env.",
    BrowserErrorCode.DEBUGGING_UNAVAILABLE:
        "Chrome started but did not open its automation (DevTools) connection in time.",
    BrowserErrorCode.CONNECT_FAILED:
        "DirectAct could not connect to Chrome.",
    BrowserErrorCode.PLAYWRIGHT_UNAVAILABLE:
        "The Playwright package is not installed on the backend (pip install playwright).",
}


class BrowserSessionError(RuntimeError):
    def __init__(self, code: BrowserErrorCode, detail: str = "") -> None:
        self.code = code
        self.detail = detail
        self.user_message = _USER_MESSAGES[code] + (f" ({detail})" if detail else "")
        super().__init__(self.user_message)


# ──────────────────────────────────────────────────────────────────────────────
# Chrome process launcher (detached; never terminated by DirectAct)
# ──────────────────────────────────────────────────────────────────────────────

class ChromeLauncher:
    def find_executable(self) -> Optional[str]:
        configured = (settings.chrome_executable_path or "").strip()
        if configured:
            return configured if Path(configured).exists() else None
        system = platform.system()
        candidates: list[str] = []
        if system == "Windows":
            for base in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), os.environ.get("LOCALAPPDATA")):
                if base:
                    candidates.append(str(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe"))
        elif system == "Darwin":
            candidates.append("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        for name in ("google-chrome", "google-chrome-stable", "chrome", "chromium", "chromium-browser"):
            found = shutil.which(name)
            if found:
                candidates.append(found)
        return next((c for c in candidates if c and Path(c).exists()), None)

    def launch(self, executable: str, user_data_dir: Path, extra_args: Optional[list[str]] = None) -> int:
        args = [
            executable,
            f"--user-data-dir={user_data_dir}",
            "--remote-debugging-port=0",
            "--remote-debugging-address=127.0.0.1",
            "--no-first-run",
            "--no-default-browser-check",
            *(extra_args or []),
            "about:blank",
        ]
        kwargs: dict[str, Any] = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL, close_fds=True)
        if platform.system() == "Windows":
            kwargs["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        else:
            kwargs["start_new_session"] = True
        proc = subprocess.Popen(args, **kwargs)
        logger.info("Launched Chrome (pid %s) for %s", proc.pid, user_data_dir)
        return proc.pid


# ──────────────────────────────────────────────────────────────────────────────
# Manager
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class _Connection:
    profile_id: str
    user_data_dir: Path
    port: int
    browser: Any                     # playwright Browser (CDP); None in pipe mode (persistent context)
    context: Any                     # default persistent BrowserContext
    connected_at: float = field(default_factory=time.time)
    launched_by_us: bool = False
    transport: str = "tcp"
    proxy: Any = None                # EgressProxy guarding this Chrome's network traffic
    closed: bool = False


@dataclass
class BrowserStatus:
    connected: bool
    profile_id: Optional[str]
    port: Optional[int] = None
    tabs: int = 0
    managed_profile_dir: Optional[str] = None
    launched_by_directact: bool = False

    def as_dict(self) -> dict:
        """Public view: no CDP port or filesystem paths (endpoint details are not exposed)."""
        return {"connected": self.connected, "profile_id": self.profile_id, "tabs": self.tabs,
                "launched_by_directact": self.launched_by_directact}


PlaywrightFactory = Callable[[], Awaitable[Any]]


async def _default_playwright_factory():
    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise BrowserSessionError(BrowserErrorCode.PLAYWRIGHT_UNAVAILABLE) from exc
    return await async_playwright().start()


class PersistentBrowserSessionManager:
    def __init__(
        self,
        authorizations: Optional[ProfileAuthorizationStore] = None,
        launcher: Optional[ChromeLauncher] = None,
        playwright_factory: Optional[PlaywrightFactory] = None,
        data_dir: Optional[Path] = None,
        profile_lookup: Callable[[str], Any] = find_profile,
        transport: Optional[str] = None,
        egress_proxy: Optional[bool] = None,
        allowlist_lookup: Optional[Callable[[str], list]] = None,
    ) -> None:
        self.transport = (transport or settings.browser_cdp_transport or "pipe").lower()
        self.use_egress_proxy = settings.browser_egress_proxy if egress_proxy is None else egress_proxy
        self._allowlist_lookup = allowlist_lookup
        self._auth = authorizations or profile_authorizations
        self._launcher = launcher or ChromeLauncher()
        self._pw_factory = playwright_factory or _default_playwright_factory
        self._data_dir = Path(data_dir) if data_dir else browser_data_dir()
        self._profile_lookup = profile_lookup
        self._playwright: Any = None
        self._connections: dict[str, _Connection] = {}
        self._session_pages: dict[str, tuple[str, Any]] = {}   # session_id → (profile_id, Page)
        self._locks: dict[str, asyncio.Lock] = {}

    # ── paths / probes ───────────────────────────────────────────────────────
    @staticmethod
    def _user_slug(user_id: str) -> str:
        return "u-" + hashlib.sha256(str(user_id).encode("utf-8")).hexdigest()[:16]

    @staticmethod
    def _key(user_id: str, profile_id: str) -> str:
        """Connections are per (Direct Act user, Chrome profile): accounts never share a browser."""
        return f"{user_id}\x1f{profile_id}"

    def managed_profile_dir(self, profile_id: str, user_id: Optional[str] = None) -> Path:
        """Chrome user-data dir DirectAct uses for this user's copy of a profile.

        Each Direct Act account gets its own directory, so one account can never
        drive (or read the signed-in sessions of) another account's browser.
        ``user_id=None`` returns the pre-isolation legacy location.
        """
        if user_id is None:
            return self._data_dir / "chrome-profiles" / profile_slug(profile_id)
        return self._data_dir / "chrome-profiles-v2" / self._user_slug(user_id) / profile_slug(profile_id)

    def _adopt_legacy_dir(self, user_id: str, profile_id: str, target: Path) -> None:
        """Move a pre-isolation profile dir to its owner, but only when exactly this
        user authorized the profile — otherwise the legacy dir is left untouched."""
        legacy = self.managed_profile_dir(profile_id)
        if target.exists() or not legacy.is_dir():
            return
        try:
            owners = self._auth.users_authorizing(profile_id)
        except Exception:
            return
        if owners != [user_id] or self.profile_locked(legacy):
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            legacy.rename(target)
            logger.info("Moved legacy Chrome profile dir for %s to its owner's isolated location", profile_id)
        except OSError as exc:
            logger.warning("Could not adopt legacy Chrome profile dir for %s: %s", profile_id, exc)

    @staticmethod
    def read_devtools_port(user_data_dir: Path) -> Optional[int]:
        try:
            first = (user_data_dir / "DevToolsActivePort").read_text(encoding="utf-8").splitlines()[0].strip()
            port = int(first)
            return port if 0 < port < 65536 else None
        except (OSError, ValueError, IndexError):
            return None

    @staticmethod
    async def endpoint_alive(port: int) -> bool:
        try:
            async with httpx.AsyncClient(timeout=1.5, trust_env=False) as client:
                resp = await client.get(f"http://127.0.0.1:{port}/json/version")
                return resp.status_code == 200 and "webSocketDebuggerUrl" in resp.text
        except Exception:
            return False

    @staticmethod
    def profile_locked(user_data_dir: Path) -> bool:
        """True when a Chrome process holds this user-data dir (Windows 'lockfile', POSIX 'SingletonLock')."""
        if (user_data_dir / "lockfile").exists():
            return True
        singleton = user_data_dir / "SingletonLock"
        return singleton.is_symlink() or singleton.exists()

    # ── profile resolution ───────────────────────────────────────────────────
    def resolve_profile(self, user_id: str, profile_id: Optional[str] = None) -> str:
        chosen = profile_id or self._auth.active_profile(user_id)
        if not chosen:
            raise BrowserSessionError(BrowserErrorCode.NO_PROFILE_SELECTED)
        if not self._auth.is_authorized(user_id, chosen):
            raise BrowserSessionError(BrowserErrorCode.PROFILE_NOT_AUTHORIZED, chosen)
        if self._profile_lookup(chosen) is None:
            raise BrowserSessionError(BrowserErrorCode.PROFILE_NOT_FOUND, chosen)
        return chosen

    # ── connection ───────────────────────────────────────────────────────────
    async def connect(self, user_id: str, profile_id: Optional[str] = None) -> BrowserStatus:
        chosen = self.resolve_profile(user_id, profile_id)
        key = self._key(user_id, chosen)
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            conn = self._connections.get(key)
            if conn is not None and self._is_connected(conn):
                return self._status(conn)
            if conn is not None:
                logger.info("CDP connection for %s was lost — reconnecting", chosen)
                self._connections.pop(key, None)
            self._enforce_quota(user_id)
            conn = await self._open(user_id, chosen)
            self._connections[key] = conn
            return self._status(conn)

    def refresh_allowlist(self, user_id: str) -> None:
        """Apply a changed private-network allowlist to this user's running proxies."""
        for key, conn in self._connections.items():
            if key.startswith(f"{user_id}\x1f") and conn.proxy is not None and self._allowlist_lookup:
                conn.proxy.set_permanent(self._allowlist_lookup(user_id))

    def _enforce_quota(self, user_id: str) -> None:
        """Resource limits: open registration must not translate into unlimited Chrome processes."""
        live = {k: c for k, c in self._connections.items() if self._is_connected(c)}
        mine = [k for k in live if k.startswith(f"{user_id}\x1f")]
        if len(mine) >= max(1, settings.max_chrome_per_user) or len(live) >= max(1, settings.max_chrome_instances):
            raise BrowserSessionError(BrowserErrorCode.CONNECT_FAILED,
                                      "Too many Chrome windows are open for Direct Act. Close one and try again.")

    async def _open(self, user_id: str, profile_id: str) -> _Connection:
        user_dir = self.managed_profile_dir(profile_id, user_id)
        self._adopt_legacy_dir(user_id, profile_id, user_dir)
        user_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(user_dir, 0o700)   # POSIX: only this OS user may read the browser profile
        except OSError:
            pass
        if self.transport == "pipe":
            return await self._open_pipe(user_id, profile_id, user_dir)
        launched = False
        port = self.read_devtools_port(user_dir)
        if not (port and await self.endpoint_alive(port)):
            if self.profile_locked(user_dir):
                # A Chrome without a DevTools endpoint owns this directory. Never kill it.
                raise BrowserSessionError(BrowserErrorCode.PROFILE_IN_USE, str(user_dir))
            executable = self._launcher.find_executable()
            if not executable:
                raise BrowserSessionError(BrowserErrorCode.CHROME_NOT_FOUND)
            stale = user_dir / "DevToolsActivePort"
            if stale.exists():
                try:
                    stale.unlink()   # stale endpoint file from a Chrome that already exited
                except OSError:
                    pass
            # TCP mode (opt-in) keeps the old behaviour: Chrome outlives the backend, so it cannot depend
            # on an in-process egress proxy. Network containment there is the agent-level URL policy only.
            self._launcher.launch(executable, user_dir)
            launched = True
            port = await self._wait_for_port(user_dir)
        browser = await self._connect_cdp(port)
        context = browser.contexts[0] if browser.contexts else await browser.new_context()
        logger.info("Attached to Chrome for profile %s over loopback CDP (%s)", profile_id,
                    "launched" if launched else "already running")
        return _Connection(profile_id, user_dir, port, browser, context, launched_by_us=launched)

    async def _start_proxy(self, user_id: str):
        if not self.use_egress_proxy:
            return None
        from app.services.browser.egress_proxy import EgressProxy
        proxy = EgressProxy()
        if self._allowlist_lookup:
            try:
                proxy.set_permanent(self._allowlist_lookup(user_id))
            except Exception:
                logger.exception("Could not load the private-network allowlist")
        await proxy.start()
        return proxy

    def chrome_args(self, user_dir: Path, proxy) -> list[str]:
        """Exactly the switches Direct Act runs its automation Chrome with (pipe transport).
        Playwright's own automation defaults are not used: no --disable-extensions,
        --disable-popup-blocking, --password-store=basic, --enable-automation …"""
        args = [
            f"--user-data-dir={user_dir}",
            "--remote-debugging-pipe",                     # process-bound CDP: no TCP endpoint exists
            "--no-first-run",
            "--no-default-browser-check",
            "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
        ]
        if proxy is not None:
            args += [f"--proxy-server={proxy.server_arg}", "--proxy-bypass-list=<-loopback>"]
        if settings.browser_headless:
            args.append("--headless=new")
        args += [a for a in (settings.browser_extra_args or "").split() if a]
        args.append("about:blank")
        return args

    async def _open_pipe(self, user_id: str, profile_id: str, user_dir: Path) -> _Connection:
        if self.profile_locked(user_dir):
            # Another Chrome (perhaps a pre-pipe TCP session) owns the dir — never kill it.
            port = self.read_devtools_port(user_dir)
            if port and await self.endpoint_alive(port):
                logger.info("Profile dir is held by a running TCP-mode Chrome; attaching to it once")
                browser = await self._connect_cdp(port)
                context = browser.contexts[0] if browser.contexts else await browser.new_context()
                return _Connection(profile_id, user_dir, port, browser, context, launched_by_us=False)
            raise BrowserSessionError(BrowserErrorCode.PROFILE_IN_USE, str(user_dir))
        executable = self._launcher.find_executable()
        if not executable:
            raise BrowserSessionError(BrowserErrorCode.CHROME_NOT_FOUND)
        proxy = await self._start_proxy(user_id)
        if self._playwright is None:
            self._playwright = await self._pw_factory()
        try:
            context = await self._playwright.chromium.launch_persistent_context(
                str(user_dir), executable_path=executable, ignore_default_args=True,
                args=self.chrome_args(user_dir, proxy), headless=settings.browser_headless,
                no_viewport=True, accept_downloads=True,
                handle_sigint=False, handle_sigterm=False, handle_sighup=False,
                timeout=float(settings.browser_launch_timeout_s) * 1000,
            )
        except Exception as exc:
            if proxy is not None:
                await proxy.stop()
            raise BrowserSessionError(BrowserErrorCode.CONNECT_FAILED, str(exc).splitlines()[0][:200]) from exc
        conn = _Connection(profile_id, user_dir, 0, None, context, launched_by_us=True, transport="pipe", proxy=proxy)
        if proxy is not None:
            from app.services.browser import egress_proxy
            egress_proxy.register(context, proxy)

        def _on_close(*_):
            conn.closed = True
            if proxy is not None:
                asyncio.ensure_future(proxy.stop())
        context.on("close", _on_close)
        logger.info("Launched Chrome for profile %s over a private pipe (no debugging port)", profile_id)
        return conn

    async def _wait_for_port(self, user_dir: Path) -> int:
        deadline = time.monotonic() + float(settings.browser_launch_timeout_s)
        while time.monotonic() < deadline:
            port = self.read_devtools_port(user_dir)
            if port and await self.endpoint_alive(port):
                return port
            await asyncio.sleep(0.25)
        raise BrowserSessionError(BrowserErrorCode.DEBUGGING_UNAVAILABLE)

    async def _connect_cdp(self, port: int):
        if self._playwright is None:
            self._playwright = await self._pw_factory()
        try:
            return await self._playwright.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
        except BrowserSessionError:
            raise
        except Exception as exc:
            raise BrowserSessionError(BrowserErrorCode.CONNECT_FAILED, str(exc)[:200]) from exc

    @staticmethod
    def _is_connected(conn: _Connection) -> bool:
        if conn.transport == "pipe":
            return not conn.closed
        try:
            return bool(conn.browser.is_connected())
        except Exception:
            return False

    def _status(self, conn: Optional[_Connection]) -> BrowserStatus:
        if conn is None:
            return BrowserStatus(connected=False, profile_id=None)
        try:
            tabs = len(conn.context.pages)
        except Exception:
            tabs = 0
        return BrowserStatus(
            connected=self._is_connected(conn), profile_id=conn.profile_id, port=conn.port, tabs=tabs,
            managed_profile_dir=str(conn.user_data_dir), launched_by_directact=conn.launched_by_us,
        )

    # ── pages / tabs ─────────────────────────────────────────────────────────
    async def page_for_session(self, session_id: str, user_id: str, profile_id: Optional[str] = None):
        """Return the agent tab for a chat session, reusing it across tasks."""
        chosen = self.resolve_profile(user_id, profile_id)
        await self.connect(user_id, chosen)
        key = self._key(user_id, chosen)
        conn = self._connections[key]
        remembered = self._session_pages.get(session_id)
        if remembered and remembered[0] == key and not self._page_closed(remembered[1]):
            return remembered[1]
        page = None
        for candidate in conn.context.pages:   # adopt the blank tab Chrome opened at launch
            if not self._page_closed(candidate) and candidate.url in ("about:blank", "chrome://newtab/", "") \
                    and candidate not in [p for _, p in self._session_pages.values()]:
                page = candidate
                break
        if page is None:
            page = await conn.context.new_page()
        self._session_pages[session_id] = (key, page)
        return page

    async def new_tab(self, session_id: str, user_id: str, url: Optional[str] = None):
        page = await self.page_for_session(session_id, user_id)
        new_page = await page.context.new_page()
        if url:
            await new_page.goto(url, wait_until="domcontentloaded")
        self._session_pages[session_id] = (self._session_pages[session_id][0], new_page)
        return new_page

    def list_tabs(self, session_id: str) -> list[Any]:
        remembered = self._session_pages.get(session_id)
        if not remembered:
            return []
        conn = self._connections.get(remembered[0])
        return [p for p in conn.context.pages if not self._page_closed(p)] if conn else []

    def switch_tab(self, session_id: str, index: int):
        tabs = self.list_tabs(session_id)
        if not 0 <= index < len(tabs):
            raise IndexError(f"No tab #{index}")
        self._session_pages[session_id] = (self._session_pages[session_id][0], tabs[index])
        return tabs[index]

    @staticmethod
    def _page_closed(page: Any) -> bool:
        try:
            return bool(page.is_closed())
        except Exception:
            return True

    async def status(self, user_id: str) -> BrowserStatus:
        active = self._auth.active_profile(user_id)
        conn = self._connections.get(self._key(user_id, active)) if active else None
        if conn is None:
            return BrowserStatus(connected=False, profile_id=active,
                                 managed_profile_dir=str(self.managed_profile_dir(active, user_id)) if active else None)
        return self._status(conn)

    def forget_session(self, session_id: str) -> None:
        """Drop the session→tab mapping only. The tab itself stays open."""
        self._session_pages.pop(session_id, None)

    # ── shutdown / explicit close ────────────────────────────────────────────
    async def detach_all(self) -> None:
        """App shutdown: drop CDP connections, keep every Chrome window open."""
        self._connections.clear()
        self._session_pages.clear()
        if self._playwright is not None:
            try:
                await self._playwright.stop()   # closes the driver pipe, not Chrome
            except Exception as exc:
                logger.debug("Playwright stop failed: %s", exc)
            self._playwright = None

    async def close_browser(self, user_id: str, profile_id: Optional[str] = None) -> bool:
        """Quit Chrome for a profile. ONLY for an explicit user request."""
        chosen = profile_id or self._auth.active_profile(user_id)
        key = self._key(user_id, chosen) if chosen else None
        conn = self._connections.pop(key, None) if key else None
        if conn is None:
            return False
        for sid, (pid, _) in list(self._session_pages.items()):
            if pid == key:
                self._session_pages.pop(sid, None)
        try:
            if conn.transport == "pipe":
                await conn.context.close()          # explicit user request only
            else:
                cdp = await conn.browser.new_browser_cdp_session()
                await cdp.send("Browser.close")
            if conn.proxy is not None:
                await conn.proxy.stop()
        except Exception as exc:
            logger.warning("Explicit Chrome close for %s failed: %s", chosen, exc)
            return False
        logger.info("Chrome for profile %s closed at the user's request", chosen)
        return True


browser_sessions = PersistentBrowserSessionManager(
    allowlist_lookup=lambda uid: profile_authorizations.network_allowlist(uid))
