"""
Chrome Profile Discovery + Browser Authorization
================================================
Discovery reads ONLY Chrome's metadata files — ``Local State`` (profile list)
and each profile's ``Preferences`` (display name / signed-in email). It never
opens cookie, password, token or key stores, and never copies a profile.

Authorization: a profile is usable by the agent only after the DirectAct user
explicitly authorizes it. Authorizations are stored per DirectAct user in
``<browser_data_dir>/authorizations.json``.
"""
from __future__ import annotations

import json
import logging
import os
import platform
import re
import tempfile
import threading
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

_PROFILE_DIR_RE = re.compile(r"^(Default|Profile \d+)$")


@dataclass(frozen=True)
class ChromeProfileInfo:
    profile_id: str        # Chrome folder name, e.g. "Default", "Profile 2"
    display_name: str
    email: str
    profile_path: str      # folder inside Chrome's User Data (metadata source only)


def browser_data_dir() -> Path:
    return Path(os.path.expanduser(settings.browser_data_dir or "~/.directact-ai"))


def chrome_user_data_dir() -> Path:
    configured = (settings.chrome_user_data_dir or "").strip()
    if configured:
        return Path(os.path.expanduser(configured))
    home = Path.home()
    system = platform.system()
    if system == "Windows":
        local = os.environ.get("LOCALAPPDATA") or str(home / "AppData" / "Local")
        return Path(local) / "Google" / "Chrome" / "User Data"
    if system == "Darwin":
        return home / "Library" / "Application Support" / "Google" / "Chrome"
    return home / ".config" / "google-chrome"


def _read_json(path: Path) -> dict:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _email_from_preferences(prefs: dict) -> str:
    for acc in prefs.get("account_info") or []:
        if isinstance(acc, dict) and acc.get("email"):
            return str(acc["email"])
    return str(((prefs.get("google") or {}).get("services") or {}).get("signin", {}).get("email", "") or "")


def discover_profiles(user_data_dir: Optional[Path] = None) -> list[ChromeProfileInfo]:
    """Return every Chrome profile found in Chrome's User Data directory."""
    root = Path(user_data_dir) if user_data_dir else chrome_user_data_dir()
    if not root.is_dir():
        logger.info("Chrome User Data directory not found: %s", root)
        return []

    info_cache = ((_read_json(root / "Local State").get("profile") or {}).get("info_cache") or {})
    folders: set[str] = {k for k in info_cache if isinstance(k, str)}
    try:
        folders |= {p.name for p in root.iterdir() if p.is_dir() and _PROFILE_DIR_RE.match(p.name)}
    except OSError as exc:
        logger.warning("Could not list Chrome profiles in %s: %s", root, exc)

    profiles: list[ChromeProfileInfo] = []
    for folder in folders:
        path = root / folder
        if not path.is_dir():
            continue
        meta = info_cache.get(folder) if isinstance(info_cache.get(folder), dict) else {}
        prefs = _read_json(path / "Preferences")
        name = meta.get("name") or (prefs.get("profile") or {}).get("name") or folder
        email = meta.get("user_name") or _email_from_preferences(prefs)
        profiles.append(ChromeProfileInfo(folder, str(name), str(email or ""), str(path)))

    def _order(p: ChromeProfileInfo):
        if p.profile_id == "Default":
            return (0, 0)
        num = re.findall(r"\d+", p.profile_id)
        return (1, int(num[0]) if num else 0)

    return sorted(profiles, key=_order)


def running_profiles(user_data_dir: Optional[Path] = None) -> dict:
    """Non-sensitive metadata about which profiles Chrome reports as open / last used.

    Read from ``Local State`` only (``profile.last_active_profiles`` / ``profile.last_used``).
    """
    root = Path(user_data_dir) if user_data_dir else chrome_user_data_dir()
    prof = (_read_json(root / "Local State").get("profile") or {})
    active = [p for p in (prof.get("last_active_profiles") or []) if isinstance(p, str)]
    return {"last_active_profiles": active, "last_used": str(prof.get("last_used") or "")}


def find_profile(profile_id: str, user_data_dir: Optional[Path] = None) -> Optional[ChromeProfileInfo]:
    return next((p for p in discover_profiles(user_data_dir) if p.profile_id == profile_id), None)


def profile_slug(profile_id: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", profile_id.strip()).strip("-").lower()
    if not slug:
        raise ValueError("Invalid profile id")
    return slug


@dataclass
class ProfileAuthorization:
    profile_id: str
    display_name: str
    authorized_at: str


class ProfileAuthorizationStore:
    """Per-user record of which Chrome profiles the agent may use, and which is active."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self._path = Path(path) if path else browser_data_dir() / "authorizations.json"
        self._lock = threading.Lock()

    def _load(self) -> dict:
        data = _read_json(self._path)
        return data if isinstance(data.get("users"), dict) else {"users": {}}

    def _save(self, data: dict) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self._path.parent, prefix=".auth-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
        os.replace(tmp, self._path)

    def authorize(self, user_id: str, profile: ChromeProfileInfo, make_active: bool = True) -> ProfileAuthorization:
        with self._lock:
            data = self._load()
            user = data["users"].setdefault(user_id, {"authorized": {}, "active": None})
            auth = ProfileAuthorization(profile.profile_id, profile.display_name, datetime.utcnow().isoformat())
            user["authorized"][profile.profile_id] = asdict(auth)
            if make_active or not user.get("active"):
                user["active"] = profile.profile_id
            self._save(data)
            return auth

    def revoke(self, user_id: str, profile_id: str) -> bool:
        with self._lock:
            data = self._load()
            user = data["users"].get(user_id)
            if not user or profile_id not in user.get("authorized", {}):
                return False
            del user["authorized"][profile_id]
            if user.get("active") == profile_id:
                user["active"] = next(iter(user["authorized"]), None)
            self._save(data)
            return True

    def set_active(self, user_id: str, profile_id: str) -> None:
        with self._lock:
            data = self._load()
            user = data["users"].get(user_id) or {}
            if profile_id not in user.get("authorized", {}):
                raise PermissionError(f"Profile '{profile_id}' is not authorized")
            user["active"] = profile_id
            data["users"][user_id] = user
            self._save(data)

    def is_authorized(self, user_id: str, profile_id: str) -> bool:
        return profile_id in (self._load()["users"].get(user_id) or {}).get("authorized", {})

    def network_allowlist(self, user_id: str) -> list[tuple[str, int]]:
        """User-approved private-network destinations (host, port) for their automation Chrome."""
        entries = (self._load()["users"].get(user_id) or {}).get("network_allow", [])
        return [(str(h), int(p)) for h, p in entries if h and p]

    def set_network_allowlist(self, user_id: str, entries: list[tuple[str, int]]) -> None:
        with self._lock:
            data = self._load()
            user = data["users"].setdefault(user_id, {"authorized": {}, "active": None})
            user["network_allow"] = [[h, int(p)] for h, p in entries]
            self._save(data)

    def users_authorizing(self, profile_id: str) -> list[str]:
        """Direct Act users that have authorized this Chrome profile."""
        return [uid for uid, u in self._load()["users"].items() if profile_id in (u or {}).get("authorized", {})]

    # ── connection mode (explicit, per Direct Act user) ──────────────────────
    def connection_mode(self, user_id: str) -> Optional[str]:
        """The browser connection mode this user explicitly chose (None → app default)."""
        mode = (self._load()["users"].get(user_id) or {}).get("connection_mode")
        return str(mode) if mode else None

    def set_connection_mode(self, user_id: str, mode: str) -> None:
        with self._lock:
            data = self._load()
            user = data["users"].setdefault(user_id, {"authorized": {}, "active": None})
            user["connection_mode"] = mode
            self._save(data)

    # ── ownership of the user's real, already-running Chrome ────────────────
    # The everyday Chrome belongs to the OS user. Only ONE Direct Act account may drive it at a
    # time; a second account gets a conflict instead of silently sharing signed-in sessions.
    def existing_chrome_owner(self) -> Optional[str]:
        owner = self._load().get("existing_chrome_owner") or {}
        return str(owner.get("user_id")) if isinstance(owner, dict) and owner.get("user_id") else None

    def claim_existing_chrome(self, user_id: str) -> bool:
        """Claim the real Chrome for ``user_id``. False when another account already owns it."""
        with self._lock:
            data = self._load()
            owner = data.get("existing_chrome_owner") or {}
            if isinstance(owner, dict) and owner.get("user_id") and owner["user_id"] != user_id:
                return False
            data["existing_chrome_owner"] = {"user_id": user_id, "claimed_at": datetime.utcnow().isoformat()}
            self._save(data)
            return True

    def release_existing_chrome(self, user_id: str) -> bool:
        with self._lock:
            data = self._load()
            owner = data.get("existing_chrome_owner") or {}
            if not isinstance(owner, dict) or owner.get("user_id") != user_id:
                return False
            data.pop("existing_chrome_owner", None)
            self._save(data)
            return True

    def authorized_ids(self, user_id: str) -> list[str]:
        return list((self._load()["users"].get(user_id) or {}).get("authorized", {}))

    def active_profile(self, user_id: str) -> Optional[str]:
        user = self._load()["users"].get(user_id) or {}
        active = user.get("active")
        return active if active in user.get("authorized", {}) else None


profile_authorizations = ProfileAuthorizationStore()
