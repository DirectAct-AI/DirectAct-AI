"""
Direct Act — authentication (server-side sessions).

Browsers authenticate with an opaque random session token kept in an HttpOnly,
SameSite=Strict cookie (``__Host-`` prefixed and Secure over HTTPS). JavaScript
never sees it. The database stores only SHA-256(token) with idle and absolute
expiry, revocation and the user's token_version (bump = sign out everywhere).

CSRF: every cookie-authenticated state-changing request must carry the
X-CSRF-Token header (HMAC of the session id, handed to the SPA in the login /
session response) and, when the browser sends one, an allowed Origin. SameSite
is a second layer, not the only one.

Non-browser clients (tests, CLI) may send the same opaque token as
``Authorization: Bearer``; it is only ever returned to clients that are not
browsers. JWTs are no longer issued or accepted.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)

COOKIE_PLAIN = "da_session"
COOKIE_SECURE = "__Host-da_session"
CSRF_HEADER = "x-csrf-token"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
_TOUCH_EVERY = timedelta(minutes=5)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def _sid(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def csrf_for(session_id: str) -> str:
    return hmac.new(settings.jwt_secret_key.encode("utf-8"), f"csrf:{session_id}".encode(), hashlib.sha256).hexdigest()


def is_browser_request(request) -> bool:
    h = request.headers
    return bool(h.get("origin") or h.get("sec-fetch-site") or h.get("sec-fetch-mode"))


def origin_allowed(origin: Optional[str], host_header: Optional[str]) -> bool:
    if not origin:
        return True
    from urllib.parse import urlsplit
    if origin.rstrip("/") in {o.rstrip("/") for o in settings.cors_origins}:
        return True
    try:
        return bool(host_header) and urlsplit(origin).netloc.lower() == host_header.lower()
    except ValueError:
        return False


async def create_session(db: AsyncSession, user, user_agent: str = "") -> tuple[str, str, object]:
    """New random session (rotation: every login gets a fresh token). Returns (token, csrf, row)."""
    from app.models.models import AuthSession
    token = secrets.token_urlsafe(32)
    now = datetime.utcnow()
    row = AuthSession(id=_sid(token), user_id=str(user.id), token_version=int(user.token_version or 0),
                      created_at=now, last_seen_at=now,
                      expires_at=now + timedelta(hours=settings.session_absolute_hours),
                      user_agent=(user_agent or "")[:200])
    db.add(row)
    await db.flush()
    return token, csrf_for(row.id), row


async def resolve_session(db: AsyncSession, token: Optional[str]):
    """(session_row, user) for a valid token, else (None, None)."""
    from app.models.models import AuthSession, User
    if not token or len(token) > 200:
        return None, None
    row = await db.get(AuthSession, _sid(token))
    if row is None or row.revoked_at is not None:
        return None, None
    now = datetime.utcnow()
    if now >= row.expires_at or now - row.last_seen_at > timedelta(minutes=settings.session_idle_minutes):
        return None, None
    user = await db.get(User, row.user_id)
    if user is None or not user.is_active or int(user.token_version or 0) != int(row.token_version or 0):
        return None, None
    if now - row.last_seen_at > _TOUCH_EVERY:
        row.last_seen_at = now
        db.add(row)
    return row, user


async def revoke_session(db: AsyncSession, session_id: str) -> None:
    from app.models.models import AuthSession
    await db.execute(update(AuthSession).where(AuthSession.id == session_id).values(revoked_at=datetime.utcnow()))


async def revoke_all_sessions(db: AsyncSession, user) -> None:
    from app.models.models import AuthSession
    user.token_version = int(user.token_version or 0) + 1
    db.add(user)
    await db.execute(update(AuthSession).where(AuthSession.user_id == str(user.id), AuthSession.revoked_at.is_(None))
                     .values(revoked_at=datetime.utcnow()))


def session_token_from(request, credentials: Optional[HTTPAuthorizationCredentials]) -> tuple[Optional[str], str]:
    """(token, via) — via is "bearer" or "cookie"."""
    if credentials is not None and credentials.credentials:
        return credentials.credentials, "bearer"
    token = request.cookies.get(COOKIE_SECURE) or request.cookies.get(COOKIE_PLAIN)
    return token, "cookie"


def set_session_cookie(response, request, token: str) -> None:
    secure = request.url.scheme == "https"
    response.set_cookie(
        COOKIE_SECURE if secure else COOKIE_PLAIN, token, httponly=True, secure=secure, samesite="strict",
        path="/", max_age=settings.session_absolute_hours * 3600,
    )


def clear_session_cookie(response) -> None:
    for name in (COOKIE_PLAIN, COOKIE_SECURE):
        response.delete_cookie(name, path="/", samesite="strict", secure=name == COOKIE_SECURE, httponly=True)


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
):
    """FastAPI dependency: authenticated user, with CSRF enforcement for cookie sessions."""
    token, via = session_token_from(request, credentials)
    row, user = await resolve_session(db, token)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Please sign in again",
                            headers={"WWW-Authenticate": "Bearer"})
    if via == "cookie" and request.method.upper() not in SAFE_METHODS:
        if not origin_allowed(request.headers.get("origin"), request.headers.get("host")):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Cross-site request refused")
        if request.headers.get("sec-fetch-site") not in (None, "same-origin", "none"):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Cross-site request refused")
        sent = request.headers.get(CSRF_HEADER, "")
        if not sent or not hmac.compare_digest(sent, csrf_for(row.id)):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Missing or invalid CSRF token")
    request.state.auth_session_id = row.id
    return user


async def user_for_websocket(websocket, db: AsyncSession, bearer: Optional[str]):
    """Handshake authentication: cookie (browsers, Origin must be allowed) or subprotocol bearer
    (non-browser clients). Returns (user, session_id) or (None, None)."""
    token = bearer or websocket.cookies.get(COOKIE_SECURE) or websocket.cookies.get(COOKIE_PLAIN)
    if not bearer and token and not websocket.headers.get("origin"):
        return None, None      # cookie auth only for real browser handshakes (which always send Origin)
    row, user = await resolve_session(db, token)
    if user is None:
        return None, None
    await db.commit()
    return user, row.id


async def session_still_valid(session_id: str) -> bool:
    """Cheap revalidation for long-lived WebSocket connections."""
    from app.core.database import AsyncSessionLocal
    from app.models.models import AuthSession, User
    async with AsyncSessionLocal() as db:
        row = await db.get(AuthSession, session_id)
        if row is None or row.revoked_at is not None or datetime.utcnow() >= row.expires_at:
            return False
        user = await db.get(User, row.user_id)
        return bool(user and user.is_active and int(user.token_version or 0) == int(row.token_version or 0))
