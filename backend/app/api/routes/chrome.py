"""
Chrome profile + browser session routes (all JWT-protected).

  GET    /chrome/profiles                       detected profiles + authorization state
  POST   /chrome/profiles/{profile_id}/authorize authorize a profile for the agent (and make it active)
  DELETE /chrome/profiles/{profile_id}/authorize revoke authorization
  POST   /chrome/profiles/{profile_id}/activate  switch the active (already authorized) profile
  GET    /browser/status                        connection state of the active profile
  POST   /browser/connect                       start/attach Chrome for the active profile
  POST   /browser/close                         quit Direct Act's Chrome (managed) / disconnect (existing)
  GET    /browser/mode                          connection mode + readiness of the user's own Chrome
  PUT    /browser/mode                          choose "existing" (your Chrome) or "managed" (separate profile)
"""
import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.core.auth_utils import get_current_user
from app.models.models import User
from app.services.browser_session import BrowserSessionError, ConnectionMode, browser_sessions
from app.services.chrome_profiles import (
    chrome_user_data_dir, discover_profiles, find_profile, profile_authorizations,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chrome"])


class ChromeProfileOut(BaseModel):
    profile_id: str
    display_name: str
    email: str
    authorized: bool
    active: bool
    managed_profile_dir: str


class ChromeProfilesOut(BaseModel):
    profiles: list[ChromeProfileOut]
    active_profile: str | None
    chrome_user_data_dir: str
    connection_mode: str = ConnectionMode.EXISTING.value
    existing_chrome: dict = {}


class BrowserModeIn(BaseModel):
    mode: str


class CloseBrowserIn(BaseModel):
    confirm: bool = False


def _profiles_payload(user_id: str) -> ChromeProfilesOut:
    authorized = set(profile_authorizations.authorized_ids(user_id))
    active = profile_authorizations.active_profile(user_id)
    return ChromeProfilesOut(
        profiles=[
            ChromeProfileOut(
                profile_id=p.profile_id, display_name=p.display_name, email=p.email,
                authorized=p.profile_id in authorized, active=p.profile_id == active,
                managed_profile_dir="",   # not exposed (SEC-32)
            )
            for p in discover_profiles()
        ],
        active_profile=active,
        chrome_user_data_dir=str(chrome_user_data_dir()),
        connection_mode=browser_sessions.mode_for(user_id).value,
        existing_chrome=browser_sessions.existing_chrome_state(user_id),
    )


def _browser_error(exc: BrowserSessionError) -> HTTPException:
    return HTTPException(status_code=409, detail={"code": exc.code.value, "message": exc.user_message})


@router.get("/chrome/profiles", response_model=ChromeProfilesOut)
async def list_profiles(current_user: User = Depends(get_current_user)):
    return _profiles_payload(str(current_user.id))


@router.post("/chrome/profiles/{profile_id}/authorize", response_model=ChromeProfilesOut)
async def authorize_profile(profile_id: str, current_user: User = Depends(get_current_user)):
    profile = find_profile(profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Chrome profile not found")
    profile_authorizations.authorize(str(current_user.id), profile, make_active=True)
    logger.info("User %s authorized Chrome profile %s", current_user.id, profile_id)
    return _profiles_payload(str(current_user.id))


@router.delete("/chrome/profiles/{profile_id}/authorize", response_model=ChromeProfilesOut)
async def revoke_profile(profile_id: str, current_user: User = Depends(get_current_user)):
    if not profile_authorizations.revoke(str(current_user.id), profile_id):
        raise HTTPException(status_code=404, detail="Profile was not authorized")
    if not profile_authorizations.authorized_ids(str(current_user.id)):
        await browser_sessions.release_existing(str(current_user.id))
    return _profiles_payload(str(current_user.id))


@router.post("/chrome/profiles/{profile_id}/activate", response_model=ChromeProfilesOut)
async def activate_profile(profile_id: str, current_user: User = Depends(get_current_user)):
    try:
        profile_authorizations.set_active(str(current_user.id), profile_id)
    except PermissionError:
        raise HTTPException(status_code=403, detail="Authorize this profile first")
    return _profiles_payload(str(current_user.id))


@router.get("/browser/status")
async def browser_status(current_user: User = Depends(get_current_user)):
    return (await browser_sessions.status(str(current_user.id))).as_dict()


@router.get("/browser/mode")
async def get_browser_mode(current_user: User = Depends(get_current_user)):
    uid = str(current_user.id)
    return {"mode": browser_sessions.mode_for(uid).value, "existing_chrome": browser_sessions.existing_chrome_state(uid)}


@router.put("/browser/mode")
async def put_browser_mode(body: BrowserModeIn, current_user: User = Depends(get_current_user)):
    """Explicit user choice. 'test_isolated' is refused outside automated tests."""
    uid = str(current_user.id)
    try:
        mode = ConnectionMode.parse(body.mode)
    except ValueError:
        raise HTTPException(status_code=422, detail="mode must be 'existing' or 'managed'")
    if mode == ConnectionMode.TEST_ISOLATED:
        raise HTTPException(status_code=403, detail="The isolated test browser is only for automated tests")
    try:
        browser_sessions.set_mode(uid, mode.value)
    except BrowserSessionError as exc:
        raise _browser_error(exc)
    if mode != ConnectionMode.EXISTING:
        await browser_sessions.release_existing(uid)
    return {"mode": mode.value, "existing_chrome": browser_sessions.existing_chrome_state(uid)}


@router.post("/browser/connect")
async def browser_connect(current_user: User = Depends(get_current_user)):
    try:
        return (await browser_sessions.connect(str(current_user.id))).as_dict()
    except BrowserSessionError as exc:
        raise _browser_error(exc)


@router.post("/browser/close")
async def browser_close(body: CloseBrowserIn, current_user: User = Depends(get_current_user)):
    if not body.confirm:
        raise HTTPException(status_code=400, detail="Closing Chrome requires confirm=true")
    closed = await browser_sessions.close_browser(str(current_user.id))
    return {"closed": closed}


class NetworkAllowlistIn(BaseModel):
    entries: list[str] = []     # "host:port"


def _fmt_entry(host: str, port: int) -> str:
    return f"[{host}]:{port}" if ":" in host else f"{host}:{port}"


def _parse_allow_entry(raw: str) -> tuple[str, int]:
    from app.services.browser.network_policy import NetLevel, classify_url, normalize_host
    raw = (raw or "").strip()
    host, sep, port_s = raw.rpartition(":")
    if not sep or not port_s.isdigit() or not (0 < int(port_s) < 65536):
        raise HTTPException(422, f"'{raw}' must look like host:port, e.g. 192.168.1.10:8080")
    host = normalize_host(host)
    verdict = classify_url(f"http://{host if ':' not in host else '[' + host + ']'}:{port_s}/")
    if verdict.level == NetLevel.BLOCK:
        raise HTTPException(422, f"{host} can never be allowed ({verdict.reason})")
    if verdict.level == NetLevel.ALLOW:
        raise HTTPException(422, f"{host} is a public address — it does not need to be allowed")
    return host, int(port_s)


@router.get("/browser/network-allowlist")
async def get_network_allowlist(current_user: User = Depends(get_current_user)):
    return {"entries": [_fmt_entry(h, p) for h, p in profile_authorizations.network_allowlist(str(current_user.id))]}


@router.put("/browser/network-allowlist")
async def put_network_allowlist(body: NetworkAllowlistIn, current_user: User = Depends(get_current_user)):
    """Private-network destinations (host:port) the user's automation Chrome may open. Narrow by design:
    one host and one port per entry; metadata/link-local addresses are never accepted."""
    if len(body.entries) > 50:
        raise HTTPException(422, "At most 50 entries")
    entries = sorted({_parse_allow_entry(e) for e in body.entries})
    profile_authorizations.set_network_allowlist(str(current_user.id), entries)
    browser_sessions.refresh_allowlist(str(current_user.id))
    return {"entries": [_fmt_entry(h, p) for h, p in entries]}
