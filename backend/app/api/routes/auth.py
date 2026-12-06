"""
Direct Act — authentication routes.

Browsers get an HttpOnly session cookie plus a CSRF token; the session token
itself is never returned to browser JavaScript. Non-browser clients (no Origin
and no Fetch-Metadata headers) also receive the opaque token for use as a
Bearer credential.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth_utils import (
    clear_session_cookie, create_session, csrf_for, get_current_user, hash_password, is_browser_request,
    origin_allowed, resolve_session, revoke_all_sessions, revoke_session, session_token_from,
    set_session_cookie, verify_password, bearer_scheme,
)
from app.core.config import settings
from app.core.database import get_db
from app.core.password_policy import MAX_LENGTH, password_problem
from app.core.rate_limit import client_ip, enforce
from app.models.models import User

# bcrypt hash of a random value: lets a login for an unknown email take as long as a real one
_DUMMY_HASH = hash_password("directact-timing-equalizer")

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["authentication"])


# ── Progressive login backoff (SEC-28) ───────────────────────────────────────
# No hard lockout (an attacker could keep a victim locked out). After a few
# failures an account requires a growing pause between attempts — 1 s, 2 s, 4 s …
# capped at 5 minutes. Attempts made during the pause are refused without being
# counted, so an attacker cannot stretch the pause, and the real user can sign in
# as soon as it ends. State resets on success and expires after 15 minutes.
class LoginBackoff:
    FREE_ATTEMPTS = 5
    MAX_DELAY = 300.0
    WINDOW = 900.0

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._state: dict[str, tuple[int, float]] = {}
        self._lock = threading.Lock()

    def _get(self, key: str, now: float) -> tuple[int, float]:
        fails, last = self._state.get(key, (0, 0.0))
        if fails and now - last > self.WINDOW:
            self._state.pop(key, None)
            return 0, 0.0
        return fails, last

    def wait_seconds(self, key: str) -> float:
        now = self._clock()
        with self._lock:
            fails, last = self._get(key, now)
            if fails < self.FREE_ATTEMPTS:
                return 0.0
            delay = min(self.MAX_DELAY, 2.0 ** (fails - self.FREE_ATTEMPTS))
            return max(0.0, delay - (now - last))

    def failure(self, key: str) -> None:
        now = self._clock()
        with self._lock:
            fails, _ = self._get(key, now)
            self._state[key] = (fails + 1, now)
            if len(self._state) > 50_000:
                for k in list(self._state)[:10_000]:
                    self._state.pop(k, None)

    def success(self, key: str) -> None:
        with self._lock:
            self._state.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._state.clear()


login_backoff = LoginBackoff()


# ── Schemas ──────────────────────────────────────────────────────────────────
class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=MAX_LENGTH)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=MAX_LENGTH)


class AuthResponse(BaseModel):
    user: dict
    csrf_token: str
    token: Optional[str] = None      # only for non-browser clients


class UserResponse(BaseModel):
    id: str
    name: str
    email: str
    avatar_url: str
    is_active: bool
    created_at: str


def _user_dict(user: User) -> dict:
    return {"id": str(user.id), "name": user.name, "email": user.email, "avatar_url": user.avatar_url or "",
            "is_active": user.is_active, "created_at": user.created_at.isoformat()}


def _check_origin(request: Request) -> None:
    # Login CSRF defence: a browser-sent Origin must be ours.
    if not origin_allowed(request.headers.get("origin"), request.headers.get("host")):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Cross-site request refused")
    if request.headers.get("sec-fetch-site") not in (None, "same-origin", "none"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Cross-site request refused")


async def _start_session(db: AsyncSession, user: User, request: Request, response: Response) -> AuthResponse:
    token, csrf, _row = await create_session(db, user, request.headers.get("user-agent", ""))
    set_session_cookie(response, request, token)
    response.headers["Cache-Control"] = "no-store"
    return AuthResponse(user=_user_dict(user), csrf_token=csrf,
                        token=None if is_browser_request(request) else token)


# ── Routes ───────────────────────────────────────────────────────────────────
@router.post("/register", response_model=AuthResponse, response_model_exclude_none=True,
             status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    """Create an account and sign it in."""
    _check_origin(request)
    if not settings.allow_registration:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="New accounts are disabled on this server.")
    enforce(f"register:{client_ip(request)}", limit=10, window_s=3600,
            message="Too many accounts created from this device. Try again later.")
    enforce("register:global", limit=200, window_s=86400,
            message="Too many new accounts today. Try again later.")
    problem = password_problem(body.password, str(body.email), body.name)
    if problem:
        raise HTTPException(422, detail=problem)
    email = str(body.email).strip().lower()
    existing = await db.execute(select(User).where(func.lower(User.email) == email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="An account with this email already exists")

    user = User(name=body.name.strip(), email=email, hashed_password=hash_password(body.password))
    db.add(user)
    await db.flush()
    await db.refresh(user)
    logger.info("New user registered: %s", user.id)
    return await _start_session(db, user, request, response)


@router.post("/login", response_model=AuthResponse, response_model_exclude_none=True)
async def login(body: LoginRequest, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    """Check credentials and start a new session (a fresh token every time)."""
    _check_origin(request)
    ip = client_ip(request)
    enforce(f"login-ip:{ip}", limit=30, window_s=300, message="Too many sign-in attempts. Wait a few minutes.")
    email = str(body.email).strip().lower()
    key = f"acct:{email}"
    wait = login_backoff.wait_seconds(key)
    if wait > 0:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            detail=f"Too many failed attempts. Try again in {int(wait) + 1} seconds.",
                            headers={"Retry-After": str(int(wait) + 1)})
    result = await db.execute(select(User).where(func.lower(User.email) == email))
    user = result.scalar_one_or_none()
    ok = verify_password(body.password, user.hashed_password if user else _DUMMY_HASH)
    if user is None or not ok:
        login_backoff.failure(key)     # unknown emails back off identically (no enumeration)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Account is deactivated")
    login_backoff.success(key)
    logger.info("User signed in: %s", user.id)
    return await _start_session(db, user, request, response)


@router.get("/session", response_model=AuthResponse, response_model_exclude_none=True)
async def current_session(request: Request, response: Response, current_user: User = Depends(get_current_user)):
    """Who is signed in on this browser, plus the CSRF token for this session."""
    response.headers["Cache-Control"] = "no-store"
    return AuthResponse(user=_user_dict(current_user), csrf_token=csrf_for(request.state.auth_session_id))


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse(**_user_dict(current_user))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request, response: Response, db: AsyncSession = Depends(get_db),
                 current_user: User = Depends(get_current_user)):
    """End this session; its live WebSocket connections are closed."""
    sid = request.state.auth_session_id
    await revoke_session(db, sid)
    clear_session_cookie(response)
    from app.core.websocket_manager import manager
    await manager.close_for_sessions({sid}, reason="Signed out")
    logger.info("User %s signed out", current_user.id)


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
async def logout_all(response: Response, db: AsyncSession = Depends(get_db),
                     current_user: User = Depends(get_current_user)):
    """End every session of this account on every device."""
    await revoke_all_sessions(db, current_user)
    clear_session_cookie(response)
    from app.core.websocket_manager import manager
    await manager.close_for_user(str(current_user.id), reason="Signed out everywhere")
    logger.info("User %s signed out everywhere", current_user.id)
