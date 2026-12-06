"""
Persistent Browser Session Manager
==================================
The ONE owner of the agent's Chrome connection (MASTER_REQUIREMENTS R2/R3).

Connection modes (explicit; the standard workflow NEVER silently falls back to another mode):

  * ``existing`` — CONNECT_TO_AUTHORIZED_EXISTING_CHROME (default). Direct Act attaches to the
    user's own, already-running Chrome — the real profile with its existing sign-ins — through
    Chrome's consent-based remote debugging (Chrome 144+: the user turns it on at
    ``chrome://inspect/#remote-debugging`` and Chrome shows its own Allow/Deny dialog for every
    connection). Chrome then writes ``DevToolsActivePort`` into its User Data folder; we connect to
    that loopback endpoint only after verifying it belongs to Chrome for this OS user. No debugging
    switches are ever added to the default profile (Chrome 136+ protection), nothing is launched,
    no cookies/passwords are read. If it is unavailable we raise a clear error (→ HITL Retry/Cancel).
  * ``managed`` — LAUNCH_USER_AUTHORIZED_PERSISTENT_PROFILE (explicit opt-in). The previous
    behaviour, described below: a separate Direct Act Chrome folder per (account, profile).
  * ``test_isolated`` — TEST_ISOLATED_BROWSER. Throw-away profile for automated tests only; refused
    unless ``BROWSER_ALLOW_TEST_ISOLATED`` is set. Never used as a fallback.

Managed mode (Chrome >= 136 compatible, no extension, no cookie access):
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
import json
import logging
import os
import platform
import shutil
import socket
import subprocess
import tempfile
import time
import uuid
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

import httpx

from app.core.config import settings
from app.services.chrome_profiles import (
    ProfileAuthorizationStore, browser_data_dir, chrome_user_data_dir, find_profile, profile_authorizations,
    profile_slug, running_profiles,
)

logger = logging.getLogger(__name__)


class ConnectionMode(str, Enum):
    EXISTING = "existing"            # CONNECT_TO_AUTHORIZED_EXISTING_CHROME
    MANAGED = "managed"              # LAUNCH_USER_AUTHORIZED_PERSISTENT_PROFILE
    TEST_ISOLATED = "test_isolated"  # TEST_ISOLATED_BROWSER (automated tests only)

    @classmethod
    def parse(cls, value: Optional[str]) -> "ConnectionMode":
        aliases = {
            "connect_to_authorized_existing_chrome": cls.EXISTING,
            "launch_user_authorized_persistent_profile": cls.MANAGED,
            "test_isolated_browser": cls.TEST_ISOLATED,
        }
        raw = (value or "").strip().lower()
        if raw in aliases:
            return aliases[raw]
        return cls(raw)


class BrowserErrorCode(str, Enum):
    NO_PROFILE_SELECTED = "no_profile_selected"
    PROFILE_NOT_AUTHORIZED = "profile_not_authorized"
    PROFILE_NOT_FOUND = "profile_not_found"
    PROFILE_IN_USE = "profile_in_use"
    CHROME_NOT_FOUND = "chrome_not_found"
    DEBUGGING_UNAVAILABLE = "debugging_unavailable"
    CONNECT_FAILED = "connect_failed"
    PLAYWRIGHT_UNAVAILABLE = "playwright_unavailable"
    EXISTING_DEBUGGING_DISABLED = "existing_debugging_disabled"
    CONSENT_NOT_GRANTED = "consent_not_granted"
    PROFILE_NOT_OPEN = "profile_not_open"
    PROFILE_CONFLICT = "profile_conflict"
    ENDPOINT_UNTRUSTED = "endpoint_untrusted"
    MODE_NOT_ALLOWED = "mode_not_allowed"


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
    BrowserErrorCode.EXISTING_DEBUGGING_DISABLED:
        "Direct Act connects to your own Chrome only with your permission. In Chrome, open "
        "chrome://inspect/#remote-debugging and turn on \"Allow remote debugging for this browser instance\" "
        "(Chrome 144 or newer), then reply Retry. Chrome will ask you to Allow the connection.",
    BrowserErrorCode.CONSENT_NOT_GRANTED:
        "Chrome did not allow Direct Act to connect. When Chrome asks whether to allow remote debugging, "
        "click Allow, then reply Retry.",
    BrowserErrorCode.PROFILE_NOT_OPEN:
        "Your running Chrome is not using the authorized profile for new tabs. Open a window of the authorized "
        "profile (and close windows of other profiles), or authorize the profile you are using, then reply Retry.",
    BrowserErrorCode.PROFILE_CONFLICT:
        "Your Chrome is already connected to a different Direct Act account on this computer. That account "
        "must disconnect Chrome first; one account's signed-in browser is never shared with another.",
    BrowserErrorCode.ENDPOINT_UNTRUSTED:
        "The Chrome debugging endpoint on this computer could not be verified as your own Google Chrome, so "
        "Direct Act refused to connect.",
    BrowserErrorCode.MODE_NOT_ALLOWED:
        "This browser connection mode is not allowed here.",
}


class BrowserSessionError(RuntimeError):
    def __init__(self, code: BrowserErrorCode, detail: str = "") -> None:
        self.code = code
        self.detail = detail
        self.user_message = _USER_MESSAGES[code] + (f" ({detail})" if detail else "")
        super().__init__(self.user_message)


def assert_not_default_user_data_dir(user_data_dir: Path) -> None:
    """Chrome 136+ protection: never put debugging switches on the user's own Chrome folder."""
    try:
        target = Path(user_data_dir).resolve()
        default = chrome_user_data_dir().resolve()
    except OSError:
        return
    if target == default or default in target.parents:
        raise BrowserSessionError(BrowserErrorCode.MODE_NOT_ALLOWED,
                                  "Direct Act never launches Chrome with debugging switches on your own Chrome folder")


# ──────────────────────────────────────────────────────────────────────────────
# Existing-Chrome endpoint discovery + verification (no cookies, no secrets)
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class ExistingEndpoint:
    port: int
    ws_path: str
    pid: Optional[int] = None
    executable: str = ""
    verified: bool = False

    @property
    def ws_url(self) -> str:
        return f"ws://127.0.0.1:{self.port}{self.ws_path}"


def read_devtools_active_port(user_data_dir: Path) -> Optional[tuple[int, str]]:
    """``DevToolsActivePort`` = "<port>\n/devtools/browser/<id>" (written by Chrome itself)."""
    try:
        lines = (Path(user_data_dir) / "DevToolsActivePort").read_text(encoding="utf-8").splitlines()
        port = int(lines[0].strip())
        path = lines[1].strip() if len(lines) > 1 else "/devtools/browser"
    except (OSError, ValueError, IndexError):
        return None
    if not (0 < port < 65536) or not path.startswith("/devtools/browser"):
        return None
    return port, path


def loopback_port_open(port: int, timeout: float = 1.0) -> bool:
    """Plain TCP check (no HTTP/WebSocket handshake, so it never triggers Chrome's consent dialog)."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def verify_endpoint_owner(port: int) -> tuple[bool, Optional[int], str, str]:
    """Check that the process listening on 127.0.0.1:<port> is Google Chrome run by this OS user,
    and that it listens on loopback only. Returns (ok, pid, executable, reason)."""
    try:
        import psutil
    except ImportError:  # pragma: no cover
        return True, None, "", "psutil unavailable — owner not verified"
    try:
        conns = [c for c in psutil.net_connections(kind="tcp")
                 if c.laddr and c.laddr.port == port and c.status == psutil.CONN_LISTEN]
    except (psutil.AccessDenied, OSError) as exc:
        return True, None, "", f"listener lookup not permitted ({exc.__class__.__name__}) — owner not verified"
    if not conns:
        return False, None, "", "nothing is listening on the endpoint"
    for c in conns:
        if c.laddr.ip not in ("127.0.0.1", "::1"):
            return False, c.pid, "", "the endpoint is reachable from the network, not loopback-only"
    pid = conns[0].pid
    try:
        proc = psutil.Process(pid)
        exe = proc.exe()
        name = Path(exe).name.lower()
        owner = proc.username()
    except (psutil.Error, OSError) as exc:
        return True, pid, "", f"process details not readable ({exc.__class__.__name__}) — owner not verified"
    if name not in ("chrome.exe", "chrome", "google chrome", "google-chrome", "google-chrome-stable"):
        return False, pid, exe, f"the endpoint belongs to {name}, not Google Chrome"
    try:
        me = psutil.Process(os.getpid()).username()
        if owner and me and owner.lower() != me.lower():
            return False, pid, exe, "the endpoint belongs to a different operating-system user"
    except psutil.Error:
        pass
    return True, pid, exe, "verified"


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
        assert_not_default_user_data_dir(user_data_dir)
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
    mode: str = ConnectionMode.MANAGED.value
    session_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    browser_context_id: str = ""     # existing mode: CDP context of the authorized profile
    agent_pages: list = field(default_factory=list)   # existing mode: tabs Direct Act opened
    chrome_pid: Optional[int] = None
    executable: str = ""
    browser_version: str = ""
    profile_dir: str = ""
    verification: str = ""


@dataclass
class BrowserStatus:
    connected: bool
    profile_id: Optional[str]
    port: Optional[int] = None
    tabs: int = 0
    managed_profile_dir: Optional[str] = None
    launched_by_directact: bool = False
    connection_mode: str = ""
    authorization_state: str = ""      # authorized | not_authorized | no_profile
    browser_version: str = ""
    session_id: str = ""
    chrome_pid: Optional[int] = None

    def as_dict(self) -> dict:
        """Public view: no CDP port or filesystem paths (endpoint details are not exposed)."""
        return {"connected": self.connected, "profile_id": self.profile_id, "tabs": self.tabs,
                "launched_by_directact": self.launched_by_directact,
                "connection_mode": self.connection_mode, "authorization_state": self.authorization_state,
                "browser_version": self.browser_version, "session_id": self.session_id}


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
        default_mode: Optional[str] = None,
        chrome_data_dir: Optional[Path] = None,
        endpoint_verifier: Optional[Callable[[int], tuple]] = None,
        port_probe: Optional[Callable[[int], bool]] = None,
    ) -> None:
        self.default_mode = ConnectionMode.parse(default_mode or settings.browser_default_mode or "existing")
        self._chrome_data_dir = Path(chrome_data_dir) if chrome_data_dir else None
        self._verify_endpoint = endpoint_verifier or verify_endpoint_owner
        self._port_probe = port_probe or loopback_port_open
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

    # ── connection mode ──────────────────────────────────────────────────────
    def mode_for(self, user_id: str) -> ConnectionMode:
        """The user's explicitly chosen mode, else the app default (existing Chrome)."""
        try:
            chosen = self._auth.connection_mode(user_id)
        except Exception:
            chosen = None
        try:
            return ConnectionMode.parse(chosen) if chosen else self.default_mode
        except ValueError:
            return self.default_mode

    def set_mode(self, user_id: str, mode: str) -> ConnectionMode:
        parsed = ConnectionMode.parse(mode)
        if parsed == ConnectionMode.TEST_ISOLATED and not settings.browser_allow_test_isolated:
            raise BrowserSessionError(BrowserErrorCode.MODE_NOT_ALLOWED,
                                      "the isolated test browser is only available to automated tests")
        self._auth.set_connection_mode(user_id, parsed.value)
        return parsed

    def chrome_data_dir(self) -> Path:
        return self._chrome_data_dir or chrome_user_data_dir()

    # ── connection ───────────────────────────────────────────────────────────
    async def connect(self, user_id: str, profile_id: Optional[str] = None) -> BrowserStatus:
        chosen = self.resolve_profile(user_id, profile_id)
        key = self._key(user_id, chosen)
        mode = self.mode_for(user_id)
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            conn = self._connections.get(key)
            if conn is not None and conn.mode == mode.value and self._is_connected(conn):
                return self._status(conn)
            if conn is not None:
                logger.info("Browser connection for %s was lost or its mode changed — reconnecting", chosen)
                self._connections.pop(key, None)
                self._drop_session_pages(key)
            self._enforce_quota(user_id)
            if mode == ConnectionMode.EXISTING:
                conn = await self._open_existing(user_id, chosen)
            elif mode == ConnectionMode.TEST_ISOLATED:
                conn = await self._open_test_isolated(user_id, chosen)
            else:
                conn = await self._open(user_id, chosen)
            self._connections[key] = conn
            self._write_status_record(user_id, conn)
            return self._status(conn)

    def _drop_session_pages(self, key: str) -> None:
        for sid, (k, _) in list(self._session_pages.items()):
            if k == key:
                self._session_pages.pop(sid, None)

    # ── CONNECT_TO_AUTHORIZED_EXISTING_CHROME ────────────────────────────────
    def existing_chrome_state(self, user_id: str) -> dict:
        """Non-sensitive readiness info for the UI (no paths, no ports)."""
        root = self.chrome_data_dir()
        ep = read_devtools_active_port(root)
        running = running_profiles(root)
        owner = self._auth.existing_chrome_owner()
        return {
            "debugging_enabled": bool(ep and self._port_probe(ep[0])),
            "open_profiles": running["last_active_profiles"],
            "last_used_profile": running["last_used"],
            "owner_is_other_account": bool(owner and owner != user_id),
        }

    async def release_existing(self, user_id: str) -> bool:
        """Disconnect this account from the user's own Chrome and give up ownership (Chrome keeps running)."""
        released = False
        for key, conn in list(self._connections.items()):
            if key.startswith(f"{user_id}") and conn.mode == ConnectionMode.EXISTING.value:
                self._connections.pop(key, None)
                self._drop_session_pages(key)
                await self._disconnect_quietly(conn.browser)
                released = True
        return self._auth.release_existing_chrome(user_id) or released

    async def _open_existing(self, user_id: str, profile_id: str) -> _Connection:
        root = self.chrome_data_dir()
        owner = self._auth.existing_chrome_owner()
        if owner and owner != user_id:
            raise BrowserSessionError(BrowserErrorCode.PROFILE_CONFLICT)
        for key, other in self._connections.items():
            if other.mode == ConnectionMode.EXISTING.value and not key.startswith(f"{user_id}\x1f") \
                    and self._is_connected(other):
                raise BrowserSessionError(BrowserErrorCode.PROFILE_CONFLICT)

        found = read_devtools_active_port(root)
        if not found or not self._port_probe(found[0]):
            # Chrome is not offering a consented debugging endpoint. Never launch, never fall back.
            raise BrowserSessionError(BrowserErrorCode.EXISTING_DEBUGGING_DISABLED)
        port, ws_path = found
        ok, pid, exe, reason = self._verify_endpoint(port)
        if not ok:
            raise BrowserSessionError(BrowserErrorCode.ENDPOINT_UNTRUSTED, reason)
        if not self._auth.claim_existing_chrome(user_id):
            raise BrowserSessionError(BrowserErrorCode.PROFILE_CONFLICT)

        endpoint = ExistingEndpoint(port, ws_path, pid, exe, verified=(reason == "verified"))
        try:
            browser = await self._connect_cdp_url(endpoint.ws_url, float(settings.browser_existing_connect_timeout_s))
        except BrowserSessionError:
            self._auth.release_existing_chrome(user_id)
            raise
        try:
            if not browser.contexts:
                # Never create a fresh (incognito-like) context in place of the user's profile.
                raise BrowserSessionError(BrowserErrorCode.CONNECT_FAILED, "Chrome exposed no browser profile")
            context = browser.contexts[0]
            cdp = await browser.new_browser_cdp_session()
            contexts = await cdp.send("Target.getBrowserContexts")
            default_ctx = str(contexts.get("defaultBrowserContextId") or "")
            profile_dir = await self._identify_default_profile(browser, cdp, root)
            if profile_dir is None:
                running = running_profiles(root)["last_active_profiles"]
                if running == [profile_id]:
                    profile_dir = profile_id   # exactly one profile open, and it is the authorized one
            if profile_dir != profile_id:
                raise BrowserSessionError(
                    BrowserErrorCode.PROFILE_NOT_OPEN,
                    f"authorized: {profile_id}; Chrome's active profile: {profile_dir or 'could not be determined'}")
        except BrowserSessionError:
            await self._disconnect_quietly(browser)
            self._auth.release_existing_chrome(user_id)
            raise
        except Exception as exc:
            await self._disconnect_quietly(browser)
            self._auth.release_existing_chrome(user_id)
            raise BrowserSessionError(BrowserErrorCode.CONNECT_FAILED, str(exc).splitlines()[0][:200]) from exc

        conn = _Connection(profile_id, root, port, browser, context, launched_by_us=False, transport="tcp",
                           mode=ConnectionMode.EXISTING.value, browser_context_id=default_ctx,
                           chrome_pid=pid, executable=exe, browser_version=getattr(browser, "version", "") or "",
                           profile_dir=profile_id, verification=reason)
        logger.info("Connected to the user's existing Chrome (profile %s, pid %s, owner check: %s)",
                    profile_id, pid, reason)
        return conn

    async def _identify_default_profile(self, browser, cdp, root: Path) -> Optional[str]:
        """Which Chrome profile folder new tabs open in: read from chrome://version in a background
        tab that is closed immediately. Only the 'Profile Path' line is used."""
        target_id = None
        try:
            created = await cdp.send("Target.createTarget", {"url": "chrome://version", "background": True})
            target_id = created.get("targetId")
            page = None
            for _ in range(40):
                for candidate in list(browser.contexts[0].pages):
                    if await self._target_id(candidate) == target_id:
                        page = candidate
                        break
                if page:
                    break
                await asyncio.sleep(0.1)
            if page is None:
                return None
            await page.wait_for_load_state("domcontentloaded", timeout=5000)
            profile_path = await page.evaluate(
                "(() => { const e = document.getElementById('profile_path'); return e ? e.innerText : ''; })()")
            if not profile_path:
                return None
            path = Path(profile_path.strip())
            try:
                if path.parent.resolve() != root.resolve():
                    return None    # a profile from a different Chrome installation / data folder
            except OSError:
                return None
            return path.name
        except Exception as exc:
            logger.info("Could not read chrome://version to identify the active profile: %s", exc)
            return None
        finally:
            if target_id:
                try:
                    await cdp.send("Target.closeTarget", {"targetId": target_id})
                except Exception:
                    pass

    @staticmethod
    async def _target_id(page) -> Optional[str]:
        try:
            session = await page.context.new_cdp_session(page)
            try:
                info = await session.send("Target.getTargetInfo")
                return info["targetInfo"]["targetId"]
            finally:
                await session.detach()
        except Exception:
            return None

    @staticmethod
    async def _disconnect_quietly(browser) -> None:
        """Drop a CDP connection to the user's Chrome. Playwright's close() on a connected
        (not launched) browser only disconnects; Chrome and its windows keep running."""
        try:
            await browser.close()
        except Exception:
            pass

    async def _connect_cdp_url(self, url: str, timeout_s: float):
        if self._playwright is None:
            self._playwright = await self._pw_factory()
        try:
            return await self._playwright.chromium.connect_over_cdp(url, timeout=timeout_s * 1000)
        except BrowserSessionError:
            raise
        except Exception as exc:
            text = str(exc).splitlines()[0][:200] if str(exc) else exc.__class__.__name__
            low = text.lower()
            if any(w in low for w in ("timeout", "closed", "403", "refused", "rejected", "denied", "1006")):
                raise BrowserSessionError(BrowserErrorCode.CONSENT_NOT_GRANTED, text) from exc
            raise BrowserSessionError(BrowserErrorCode.CONNECT_FAILED, text) from exc

    # ── TEST_ISOLATED_BROWSER (tests only) ───────────────────────────────────
    async def _open_test_isolated(self, user_id: str, profile_id: str) -> _Connection:
        if not settings.browser_allow_test_isolated:
            raise BrowserSessionError(BrowserErrorCode.MODE_NOT_ALLOWED,
                                      "the isolated test browser is only available to automated tests")
        root = self._data_dir / "test-isolated"
        root.mkdir(parents=True, exist_ok=True)
        user_dir = Path(tempfile.mkdtemp(prefix=self._user_slug(user_id) + "-", dir=root))
        conn = await self._open_pipe(user_id, profile_id, user_dir)
        conn.mode = ConnectionMode.TEST_ISOLATED.value
        return conn

    # ── connection status record (no cookies, passwords or tokens) ───────────
    def _write_status_record(self, user_id: str, conn: _Connection) -> None:
        record = {
            "session_id": conn.session_id,
            "connection_type": conn.mode,
            "connection_state": "connected",
            "authorization_state": "authorized",
            "profile_directory": conn.profile_dir or conn.profile_id,
            "user_data_directory": str(conn.user_data_dir),
            "chrome_pid": conn.chrome_pid,
            "chrome_executable": conn.executable,
            "browser_version": conn.browser_version,
            "endpoint_owner_check": conn.verification,
            "connected_at": datetime.utcfromtimestamp(conn.connected_at).isoformat() + "Z",
        }
        try:
            path = self._data_dir / "connection-status" / f"{self._user_slug(user_id)}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".status-", suffix=".json")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(record, fh, indent=2)
            os.replace(tmp, path)
        except OSError as exc:
            logger.debug("Could not write browser status record: %s", exc)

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
        if not browser.contexts:   # never substitute an empty, incognito-like context
            raise BrowserSessionError(BrowserErrorCode.CONNECT_FAILED, "Chrome exposed no browser profile")
        context = browser.contexts[0]
        logger.info("Attached to Chrome for profile %s over loopback CDP (%s)", profile_id,
                    "launched" if launched else "already running")
        return _Connection(profile_id, user_dir, port, browser, context, launched_by_us=launched,
                           profile_dir=profile_id, browser_version=getattr(browser, "version", "") or "")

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
        assert_not_default_user_data_dir(user_dir)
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
                if not browser.contexts:
                    raise BrowserSessionError(BrowserErrorCode.CONNECT_FAILED, "Chrome exposed no browser profile")
                return _Connection(profile_id, user_dir, port, browser, browser.contexts[0], launched_by_us=False,
                                   profile_dir=profile_id)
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
        conn = _Connection(profile_id, user_dir, 0, None, context, launched_by_us=True, transport="pipe", proxy=proxy,
                           profile_dir=profile_id)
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
        if conn.mode == ConnectionMode.EXISTING.value:
            tabs = len(self._agent_pages(conn))
        return BrowserStatus(
            connected=self._is_connected(conn), profile_id=conn.profile_id, port=conn.port, tabs=tabs,
            managed_profile_dir=str(conn.user_data_dir), launched_by_directact=conn.launched_by_us,
            connection_mode=conn.mode, authorization_state="authorized", browser_version=conn.browser_version,
            session_id=conn.session_id, chrome_pid=conn.chrome_pid,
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
        if conn.mode == ConnectionMode.EXISTING.value:
            # Work in the person's existing window: reuse an EMPTY tab of the authorized profile
            # (New Tab / about:blank) if there is one, else open one new tab in that same window.
            # Tabs with content are never touched.
            page = await self._adopt_empty_tab(conn)
            if page is None:
                page = await conn.context.new_page()
            self._register_agent_page(conn, page)
            self._session_pages[session_id] = (key, page)
            try:
                await page.bring_to_front()
            except Exception:
                pass
            return page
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
        self.register_agent_page(new_page)
        if url:
            await new_page.goto(url, wait_until="domcontentloaded")
        self._session_pages[session_id] = (self._session_pages[session_id][0], new_page)
        return new_page

    def list_tabs(self, session_id: str) -> list[Any]:
        remembered = self._session_pages.get(session_id)
        if not remembered:
            return []
        conn = self._connections.get(remembered[0])
        if conn is None:
            return []
        if conn.mode == ConnectionMode.EXISTING.value:
            return self._agent_pages(conn)
        return [p for p in conn.context.pages if not self._page_closed(p)]

    _EMPTY_TAB_URLS = ("", "about:blank", "chrome://newtab/", "chrome://new-tab-page/",
                       "chrome://new-tab-page-third-party/")

    @classmethod
    def _is_empty_tab_url(cls, url: str) -> bool:
        return (url or "").strip().lower() in cls._EMPTY_TAB_URLS

    async def _adopt_empty_tab(self, conn: _Connection) -> Any:
        """An empty tab (New Tab / about:blank) in the authorized profile that no chat session uses."""
        in_use = {id(p) for _, p in self._session_pages.values()} | {id(p) for p in conn.agent_pages}
        candidates = [p for p in conn.context.pages
                      if not self._page_closed(p) and self._is_empty_tab_url(p.url) and id(p) not in in_use]
        if not candidates:
            return None
        allowed: Optional[set] = None
        if conn.browser is not None and conn.browser_context_id:
            try:   # only tabs of the authorized profile (Chrome's default browser context)
                cdp = await conn.browser.new_browser_cdp_session()
                targets = (await cdp.send("Target.getTargets")).get("targetInfos", [])
                allowed = {t["targetId"] for t in targets if t.get("type") == "page"
                           and t.get("browserContextId") == conn.browser_context_id}
            except Exception as exc:
                logger.debug("Could not list Chrome targets: %s", exc)
                return None
        for page in candidates:
            if allowed is None or await self._target_id(page) in allowed:
                logger.info("Reusing an empty tab in the person's Chrome window for the task")
                return page
        return None

    # ── tab scoping in the user's own Chrome ────────────────────────────────
    def _register_agent_page(self, conn: _Connection, page: Any) -> None:
        if page not in conn.agent_pages:
            conn.agent_pages.append(page)

    def _agent_pages(self, conn: _Connection) -> list[Any]:
        conn.agent_pages[:] = [p for p in conn.agent_pages if not self._page_closed(p)]
        return list(conn.agent_pages)

    def _conn_for_page(self, page: Any) -> Optional[_Connection]:
        try:
            ctx = page.context
        except Exception:
            return None
        for conn in self._connections.values():
            if conn.context is ctx:
                return conn
        return None

    def register_agent_page(self, page: Any) -> None:
        """Record a tab the agent opened (new_tab / popup) so it may be used later."""
        conn = self._conn_for_page(page)
        if conn is not None and conn.mode == ConnectionMode.EXISTING.value:
            self._register_agent_page(conn, page)

    def tabs_for_page(self, page: Any) -> list[Any]:
        """Tabs the agent may see/switch to. In the user's own Chrome that is ONLY the tabs Direct Act
        opened — never the user's other tabs or other profiles' windows."""
        conn = self._conn_for_page(page)
        if conn is not None and conn.mode == ConnectionMode.EXISTING.value:
            if page not in conn.agent_pages and not self._page_closed(page):
                self._register_agent_page(conn, page)   # the page the agent is on is its own
            return self._agent_pages(conn)
        try:
            return [p for p in page.context.pages if not p.is_closed()]
        except Exception:
            return []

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
                                 managed_profile_dir=str(self.managed_profile_dir(active, user_id)) if active else None,
                                 connection_mode=self.mode_for(user_id).value,
                                 authorization_state="authorized" if active else "no_profile")
        return self._status(conn)

    def forget_session(self, session_id: str) -> None:
        """Drop the session→tab mapping only. The tab itself stays open."""
        self._session_pages.pop(session_id, None)

    # ── shutdown / explicit close ────────────────────────────────────────────
    async def detach_all(self) -> None:
        """App shutdown: drop CDP connections, keep every Chrome window open.
        Ownership of the user's own Chrome is kept so the same account reconnects after a restart."""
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
        if conn.mode == ConnectionMode.EXISTING.value:
            # The user's own Chrome is never quit by Direct Act: disconnect and release ownership only.
            await self._disconnect_quietly(conn.browser)
            self._auth.release_existing_chrome(user_id)
            logger.info("Disconnected from the user's Chrome (profile %s); Chrome keeps running", chosen)
            return True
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


def register_agent_page(page: Any) -> None:
    """Module-level hook for the action executor (new tabs the agent opens)."""
    browser_sessions.register_agent_page(page)


def tabs_for_page(page: Any) -> list[Any]:
    return browser_sessions.tabs_for_page(page)


browser_sessions = PersistentBrowserSessionManager(
    allowlist_lookup=lambda uid: profile_authorizations.network_allowlist(uid))
