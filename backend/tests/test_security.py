"""Security regression tests (see .directact/security/SECURITY_FINDINGS.md)."""
import asyncio
import json
import os
import tempfile
import time
from datetime import datetime, timedelta, timezone

_TMP = tempfile.mkdtemp(prefix="directact-sec-")
os.environ.setdefault("DATABASE_URL", f"sqlite+aiosqlite:///{_TMP}/sec.db")
os.environ.setdefault("GEMINI_API_KEY", "")
os.environ.setdefault("OPENAI_API_KEY", "")
os.environ.setdefault("AUDIT_LOG_PATH", f"{_TMP}/audit.log")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from starlette.websockets import WebSocketDisconnect  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.rate_limit import RateLimiter  # noqa: E402
from app.main import app  # noqa: E402
from app.services.browser.action_policy import PolicyLevel, classify_action  # noqa: E402
from app.services.browser.actions import parse_action  # noqa: E402
from app.services.browser.inspector import PageSnapshot  # noqa: E402
from app.services.browser.network_policy import NetLevel, classify_url, classify_url_resolved, hosts_in_text  # noqa: E402
from app.services.browser import documents  # noqa: E402


def _snap(url="https://shop.test/"):
    return PageSnapshot(url=url, title="t", text="", headings=[], elements=[], signals={}, scroll={})


# ── F-02 network policy ───────────────────────────────────────────────────────
@pytest.mark.parametrize("url", [
    "http://169.254.169.254/latest/meta-data/", "http://[fe80::1]/", "http://0.0.0.0:8000/",
    "http://metadata.google.internal/computeMetadata/v1/", "http://[::ffff:169.254.169.254]/",
    "http://2852039166/", "http://0xa9.0xfe.0xa9.0xfe/", "http://224.0.0.1/",
])
def test_metadata_link_local_and_reserved_are_blocked(url):
    assert classify_url(url).level == NetLevel.BLOCK
    assert classify_url(url, intended_hosts={"169.254.169.254"}).level == NetLevel.BLOCK


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:8000/", "http://localhost:3000/admin", "http://192.168.1.1/", "http://10.0.0.5/",
    "http://172.16.4.2/", "http://router.local/", "http://intranet/", "http://2130706433/", "http://127.1/",
    "http://[::1]/", "http://100.64.0.10/", "http://app.internal/",
])
def test_private_and_loopback_need_approval_unless_user_named_them(url):
    assert classify_url(url).level == NetLevel.CONFIRM
    from urllib.parse import urlsplit
    host = urlsplit(url).hostname
    if host not in ("2130706433", "127.1"):
        assert classify_url(url, intended_hosts={host}).level == NetLevel.ALLOW


def test_public_destinations_allowed_and_user_hosts_extracted():
    assert classify_url("https://www.wikipedia.org/wiki/X").level == NetLevel.ALLOW
    hosts = hosts_in_text("open http://192.168.1.1/setup and localhost:3000 then example.com")
    assert {"192.168.1.1", "localhost", "example.com"} <= hosts


async def test_dns_resolution_to_internal_address_is_not_public():
    d = await classify_url_resolved("http://localhost.localdomain/")   # resolves to 127.0.0.1 or is local-named
    assert d.level != NetLevel.ALLOW


def test_action_policy_applies_network_rules():
    nav = parse_action({"action": "navigate", "url": "http://192.168.0.1/"})
    assert classify_action(nav, _snap()).level == PolicyLevel.CONFIRM
    assert classify_action(nav, _snap(), intended_hosts={"192.168.0.1"}).level == PolicyLevel.ALLOW
    meta = parse_action({"action": "read_document", "url": "http://169.254.169.254/latest"})
    assert classify_action(meta, _snap(), intended_hosts={"169.254.169.254"}).level == PolicyLevel.DENY


# ── F-07 documents ────────────────────────────────────────────────────────────
async def test_document_parsing_is_time_limited(monkeypatch):
    def slow(*_a, **_k):
        time.sleep(1.0)
    monkeypatch.setattr(documents, "extract_document", slow)
    with pytest.raises(documents.DocumentError, match="longer than"):
        await documents.extract_document_async(b"%PDF-1.4", timeout=0.2)


# ── rate limiter ──────────────────────────────────────────────────────────────
def test_rate_limiter_window():
    now = [0.0]
    rl = RateLimiter(clock=lambda: now[0])
    assert [rl.hit("k", 2, 10) for _ in range(3)][:2] == [0.0, 0.0]
    assert rl.hit("k", 2, 10) > 0
    now[0] = 10.1
    assert rl.hit("k", 2, 10) == 0.0


# ── API / auth / WebSocket ────────────────────────────────────────────────────
@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


PW = "correct horse battery staple"
APP = "http://testserver"          # the TestClient's own origin


def _register(c, email=None, password=PW, headers=None):
    email = email or f"s{time.time_ns()}@example.com"
    r = c.post("/api/v1/auth/register", json={"name": "S", "email": email, "password": password}, headers=headers or {})
    return r, email


def _bearer(t):
    return {"Authorization": f"Bearer {t}"}


def test_security_headers(client):
    r = client.get("/api/v1/health")
    for h, v in {"x-content-type-options": "nosniff", "x-frame-options": "DENY", "referrer-policy": "no-referrer"}.items():
        assert r.headers[h] == v
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"


# ── SEC-29 password policy ───────────────────────────────────────────────────
@pytest.mark.parametrize("pw", ["short7!", "fourteen-chars", "password1234567890", "aaaaaaaaaaaaaaaaaa",
                                "abcdefghijklmnopq", "1234567890123456"])
def test_weak_passwords_are_refused(client, pw):
    r, _ = _register(client, password=pw)
    assert r.status_code == 422, pw


def test_password_built_on_email_is_refused(client):
    r, _ = _register(client, email="jonathan.smith@example.com", password="jonathansmith2026!")
    assert r.status_code == 422 and "email" in r.json()["detail"]


def test_long_passphrase_accepted_and_errors_are_generic(client):
    r, email = _register(client)
    assert r.status_code == 201
    bad = client.post("/api/v1/auth/login", json={"email": email, "password": "wrong-password"})
    unknown = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong-password"})
    assert bad.status_code == unknown.status_code == 401 and bad.json() == unknown.json()


def test_email_is_case_insensitive_for_duplicates_and_login(client):
    r, email = _register(client, email=f"Mixed{time.time_ns()}@Example.com")
    assert r.status_code == 201
    assert _register(client, email=email.lower())[0].status_code == 409
    assert client.post("/api/v1/auth/login", json={"email": email.upper(), "password": PW}).status_code == 200


# ── SEC-28 progressive backoff instead of lockout ───────────────────────────
def test_login_backoff_grows_and_cannot_be_stretched(client, monkeypatch):
    from app.api.routes.auth import login_backoff
    now = [1000.0]
    monkeypatch.setattr(login_backoff, "_clock", lambda: now[0])
    _, email = _register(client)
    login = lambda pw: client.post("/api/v1/auth/login", json={"email": email, "password": pw})  # noqa: E731
    assert [login("nope-nope").status_code for _ in range(5)] == [401] * 5
    r = login("nope-nope")
    assert r.status_code == 429 and int(r.headers["retry-after"]) >= 1
    # attempts during the pause are refused and NOT counted: the attacker cannot extend it
    for _ in range(20):
        assert login(PW).status_code == 429
    now[0] += 1.1
    assert login("nope-nope").status_code == 401            # 6th real failure → next pause 2 s
    now[0] += 1.0
    assert login(PW).status_code == 429
    now[0] += 1.1
    assert login(PW).status_code == 200                       # the real user gets in after the pause
    assert login("nope-nope").status_code == 401              # and success reset the counter


def test_backoff_pause_is_capped():
    from app.api.routes.auth import LoginBackoff
    now = [0.0]
    b = LoginBackoff(clock=lambda: now[0])
    for _ in range(40):
        b.failure("k")
        now[0] += 1
    assert b.wait_seconds("k") <= LoginBackoff.MAX_DELAY
    now[0] += LoginBackoff.WINDOW + 1
    assert b.wait_seconds("k") == 0


def test_registration_is_rate_limited(client):
    codes = [_register(client)[0].status_code for _ in range(11)]
    assert codes[:10] == [201] * 10 and codes[10] == 429


def test_registration_can_be_disabled(client, monkeypatch):
    monkeypatch.setattr(settings, "allow_registration", False)
    assert _register(client)[0].status_code == 403


# ── SEC-24 cookie sessions, CSRF, no token for browsers ─────────────────────
def test_browser_login_gets_httponly_cookie_and_no_token(client):
    r, email = _register(client, headers={"Origin": APP, "Sec-Fetch-Site": "same-origin"})
    assert r.status_code == 201
    body = r.json()
    assert "token" not in body and len(body["csrf_token"]) == 64
    cookie = r.headers["set-cookie"].lower()
    assert cookie.startswith("da_session=") and "httponly" in cookie and "samesite=strict" in cookie and "path=/" in cookie
    assert r.headers["cache-control"] == "no-store"
    s = client.get("/api/v1/auth/session")
    assert s.status_code == 200 and s.json()["user"]["email"] == email and s.json()["csrf_token"] == body["csrf_token"]


def test_cookie_requests_need_csrf_and_same_origin(client):
    r, _ = _register(client, headers={"Origin": APP})
    csrf = r.json()["csrf_token"]
    url = "/api/v1/sessions"
    assert client.post(url, json={"name": "x"}).status_code == 403                                   # no CSRF token
    assert client.post(url, json={"name": "x"}, headers={"X-CSRF-Token": "0" * 64}).status_code == 403
    assert client.post(url, json={"name": "x"}, headers={"X-CSRF-Token": csrf,
                                                        "Origin": "https://evil.example"}).status_code == 403
    assert client.post(url, json={"name": "x"}, headers={"X-CSRF-Token": csrf,
                                                        "Sec-Fetch-Site": "cross-site"}).status_code == 403
    ok = client.post(url, json={"name": "x"}, headers={"X-CSRF-Token": csrf, "Origin": APP,
                                                      "Sec-Fetch-Site": "same-origin"})
    assert ok.status_code == 201
    assert client.get(url).status_code == 200                                                        # safe method


def test_login_from_another_site_is_refused(client):
    _, email = _register(client)
    r = client.post("/api/v1/auth/login", json={"email": email, "password": PW}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def test_old_jwts_and_garbage_tokens_are_not_accepted(client):
    import base64, hashlib, hmac as _h
    r, _ = _register(client)
    uid = client.get("/api/v1/auth/me", headers=_bearer(r.json()["token"])).json()["id"]
    client.cookies.clear()
    b64 = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()  # noqa: E731
    head, body = b64({"alg": "HS256", "typ": "JWT"}), b64({"sub": uid, "tv": 0, "exp": int(time.time()) + 3600})
    sig = base64.urlsafe_b64encode(_h.new(settings.jwt_secret_key.encode(), f"{head}.{body}".encode(),
                                          hashlib.sha256).digest()).rstrip(b"=").decode()
    legacy = f"{head}.{body}.{sig}"           # a correctly signed token of the retired JWT scheme
    for t in (legacy, "x" * 43, "", "a" * 500):
        assert client.get("/api/v1/auth/me", headers=_bearer(t)).status_code == 401
    client.cookies.set("da_session", legacy)
    assert client.get("/api/v1/auth/me").status_code == 401


def test_each_login_gets_a_new_session_and_logout_ends_only_that_one(client):
    r, email = _register(client)
    t1 = r.json()["token"]
    t2 = client.post("/api/v1/auth/login", json={"email": email, "password": PW}).json()["token"]
    assert t1 != t2
    client.cookies.clear()
    assert client.post("/api/v1/auth/logout", headers=_bearer(t1)).status_code == 204
    assert client.get("/api/v1/auth/me", headers=_bearer(t1)).status_code == 401
    assert client.get("/api/v1/auth/me", headers=_bearer(t2)).status_code == 200


def test_logout_all_ends_every_session(client):
    r, email = _register(client)
    t1 = r.json()["token"]
    t2 = client.post("/api/v1/auth/login", json={"email": email, "password": PW}).json()["token"]
    client.cookies.clear()
    assert client.post("/api/v1/auth/logout-all", headers=_bearer(t2)).status_code == 204
    for t in (t1, t2):
        assert client.get("/api/v1/auth/me", headers=_bearer(t)).status_code == 401
    t3 = client.post("/api/v1/auth/login", json={"email": email, "password": PW}).json()["token"]
    assert client.get("/api/v1/auth/me", headers=_bearer(t3)).status_code == 200


def test_idle_and_absolute_expiry(client, monkeypatch):
    t = _register(client)[0].json()["token"]
    client.cookies.clear()
    assert client.get("/api/v1/auth/me", headers=_bearer(t)).status_code == 200
    monkeypatch.setattr(settings, "session_idle_minutes", -1)
    assert client.get("/api/v1/auth/me", headers=_bearer(t)).status_code == 401
    monkeypatch.setattr(settings, "session_idle_minutes", 1440)
    from app.core import auth_utils
    real = auth_utils.datetime

    class Later(real):
        @classmethod
        def utcnow(cls):
            return real.utcnow() + timedelta(hours=settings.session_absolute_hours + 1)
    monkeypatch.setattr(auth_utils, "datetime", Later)
    assert client.get("/api/v1/auth/me", headers=_bearer(t)).status_code == 401


def test_database_stores_only_a_hash_of_the_session_token(client):
    t = _register(client)[0].json()["token"]
    from app.core.database import AsyncSessionLocal
    from app.models.models import AuthSession
    from sqlalchemy import select

    async def ids():
        async with AsyncSessionLocal() as db:
            return [row.id for row in (await db.execute(select(AuthSession))).scalars()]
    stored = client.portal.call(ids)
    assert t not in stored and hashlib_sha256(t) in stored


def hashlib_sha256(t):
    import hashlib
    return hashlib.sha256(t.encode()).hexdigest()


def _session(c, token):
    return c.post("/api/v1/sessions", json={"name": "s"}, headers=_bearer(token)).json()["id"]


# ── SEC-24/31 WebSocket authentication ──────────────────────────────────────
def test_websocket_auth_origin_and_no_query_tokens(client):
    token = _register(client)[0].json()["token"]
    sid = _session(client, token)
    client.cookies.clear()
    with client.websocket_connect(f"/ws/{sid}", subprotocols=["directact.v1", token]) as ws:
        assert ws.accepted_subprotocol == "directact.v1"
        ws.send_text(json.dumps({"type": "ping"}))
    for kwargs, code in [
        (dict(subprotocols=["directact.v1", token], headers={"Origin": "https://evil.example"}), 4003),
        (dict(subprotocols=["directact.v1", "not-a-token"]), 4001),
        (dict(subprotocols=["directact.v1"]), 4001),                                    # nothing at all
    ]:
        with pytest.raises(WebSocketDisconnect) as e:
            with client.websocket_connect(f"/ws/{sid}", **kwargs) as ws:
                ws.receive_text()
        assert e.value.code == code
    with pytest.raises(WebSocketDisconnect) as e:                                       # URL tokens are refused
        with client.websocket_connect(f"/ws/{sid}?token={token}") as ws:
            ws.receive_text()
    assert e.value.code == 4001


def test_websocket_cookie_auth_requires_browser_origin(client):
    r, _ = _register(client, headers={"Origin": APP})
    csrf = r.json()["csrf_token"]
    sid = client.post("/api/v1/sessions", json={"name": "s"}, headers={"X-CSRF-Token": csrf, "Origin": APP}).json()["id"]
    with client.websocket_connect(f"/ws/{sid}", subprotocols=["directact.v1"], headers={"Origin": APP}) as ws:
        assert ws.accepted_subprotocol == "directact.v1"
    with pytest.raises(WebSocketDisconnect) as e:                 # cookie without Origin (not a browser) → refused
        with client.websocket_connect(f"/ws/{sid}", subprotocols=["directact.v1"]) as ws:
            ws.receive_text()
    assert e.value.code == 4001
    with pytest.raises(WebSocketDisconnect) as e:                 # cross-site page using the victim's cookie
        with client.websocket_connect(f"/ws/{sid}", subprotocols=["directact.v1"],
                                      headers={"Origin": "https://evil.example"}) as ws:
            ws.receive_text()
    assert e.value.code == 4003


def test_logout_closes_live_websocket(client):
    r, email = _register(client)
    token = r.json()["token"]
    sid = _session(client, token)
    client.cookies.clear()
    with client.websocket_connect(f"/ws/{sid}", subprotocols=["directact.v1", token]) as ws:
        ws.send_text(json.dumps({"type": "ping"}))
        assert client.post("/api/v1/auth/logout", headers=_bearer(token)).status_code == 204
        with pytest.raises(WebSocketDisconnect) as e:
            for _ in range(100):
                ws.receive_text()
        assert e.value.code == 4001


def test_revoked_session_cannot_send_further_messages(client):
    """Per-message revalidation: even a socket the manager does not know about is cut off."""
    r, email = _register(client)
    token = r.json()["token"]
    sid = _session(client, token)
    client.cookies.clear()
    other = client.post("/api/v1/auth/login", json={"email": email, "password": PW}).json()["token"]
    client.cookies.clear()
    from app.core.websocket_manager import manager
    with client.websocket_connect(f"/ws/{sid}", subprotocols=["directact.v1", token]) as ws:
        manager.auth_meta.clear()                       # simulate a missed close notification
        assert client.post("/api/v1/auth/logout-all", headers=_bearer(other)).status_code == 204
        ws.send_text(json.dumps({"type": "ping"}))
        with pytest.raises(WebSocketDisconnect) as e:
            for _ in range(100):
                ws.receive_text()
        assert e.value.code == 4001


# ── SEC-30 quotas ────────────────────────────────────────────────────────────
def test_conversation_quota(client, monkeypatch):
    token = _register(client)[0].json()["token"]
    client.cookies.clear()
    monkeypatch.setattr(settings, "max_conversations_per_user", 2)
    codes = [client.post("/api/v1/sessions", json={"name": "s"}, headers=_bearer(token)).status_code for _ in range(3)]
    assert codes == [201, 201, 409]


def test_oversized_chat_message_is_refused(client):
    token = _register(client)[0].json()["token"]
    sid = _session(client, token)
    client.cookies.clear()
    with client.websocket_connect(f"/ws/{sid}", subprotocols=["directact.v1", token]) as ws:
        ws.send_text(json.dumps({"type": "chat_message", "content": "x" * 9000}))
        for _ in range(50):
            m = json.loads(ws.receive_text())
            if m["type"] == "text_chunk" and "too long" in m["content"]:
                break
        else:
            raise AssertionError("no size notice")
        ws.send_text("y" * 70_000)
        for _ in range(50):
            m = json.loads(ws.receive_text())
            if m["type"] in ("error_occurred", "error") and "too large" in json.dumps(m).lower():
                break
        else:
            raise AssertionError("no frame-size error")


def test_action_log_does_not_store_secrets():
    from app.services.memory_redaction import redact
    assert "hunter2" not in redact("log in with password: hunter2")
