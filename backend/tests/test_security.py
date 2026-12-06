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

import jwt  # noqa: E402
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


def _register(c, email=None, password="secret123!"):
    email = email or f"s{time.time_ns()}@example.com"
    r = c.post("/api/v1/auth/register", json={"name": "S", "email": email, "password": password})
    return r, email


def test_security_headers(client):
    r = client.get("/api/v1/health")
    for h, v in {"x-content-type-options": "nosniff", "x-frame-options": "DENY", "referrer-policy": "no-referrer"}.items():
        assert r.headers[h] == v
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"


def test_password_policy_and_generic_errors(client):
    r, _ = _register(client, password="short7!")
    assert r.status_code == 422
    r, email = _register(client)
    assert r.status_code == 201
    bad = client.post("/api/v1/auth/login", json={"email": email, "password": "wrong-password"})
    unknown = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong-password"})
    assert bad.status_code == unknown.status_code == 401 and bad.json() == unknown.json()


def test_login_lockout_after_repeated_failures(client):
    _, email = _register(client)
    codes = [client.post("/api/v1/auth/login", json={"email": email, "password": "nope-nope"}).status_code for _ in range(9)]
    assert codes[:8] == [401] * 8 and codes[8] == 429
    # even the right password is refused while locked
    assert client.post("/api/v1/auth/login", json={"email": email, "password": "secret123!"}).status_code == 429


def test_registration_is_rate_limited(client):
    codes = [_register(client)[0].status_code for _ in range(11)]
    assert codes[:10] == [201] * 10 and codes[10] == 429


def test_jwt_validation_rejects_forged_and_unsafe_tokens(client):
    r, _ = _register(client)
    token = r.json()["token"]
    uid = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).json()["id"]
    exp = datetime.now(timezone.utc) + timedelta(hours=1)
    forged = [
        jwt.encode({"sub": uid, "exp": exp, "tv": 0}, "wrong-secret", algorithm="HS256"),
        jwt.encode({"sub": uid, "exp": exp, "tv": 0}, None, algorithm="none"),
        jwt.encode({"sub": uid, "tv": 0}, settings.jwt_secret_key, algorithm="HS256"),                 # no exp
        jwt.encode({"sub": uid, "exp": datetime.now(timezone.utc) - timedelta(seconds=5), "tv": 0},
                   settings.jwt_secret_key, algorithm="HS256"),                                         # expired
        jwt.encode({"sub": uid, "exp": exp, "tv": 0}, settings.jwt_secret_key, algorithm="HS512"),    # alg swap
    ]
    for t in forged:
        assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {t}"}).status_code == 401, t


def test_logout_revokes_existing_tokens_everywhere(client):
    r, email = _register(client)
    t1 = r.json()["token"]
    t2 = client.post("/api/v1/auth/login", json={"email": email, "password": "secret123!"}).json()["token"]
    h1 = {"Authorization": f"Bearer {t1}"}
    assert client.post("/api/v1/auth/logout", headers=h1).status_code == 204
    for t in (t1, t2):
        assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {t}"}).status_code == 401
    t3 = client.post("/api/v1/auth/login", json={"email": email, "password": "secret123!"}).json()["token"]
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {t3}"}).status_code == 200


def _session(c, token):
    return c.post("/api/v1/sessions", json={"name": "s"}, headers={"Authorization": f"Bearer {token}"}).json()["id"]


def test_websocket_token_via_subprotocol_and_origin_checks(client):
    token = _register(client)[0].json()["token"]
    sid = _session(client, token)
    with client.websocket_connect(f"/ws/{sid}", subprotocols=["directact.v1", token]) as ws:
        assert ws.accepted_subprotocol == "directact.v1"
        ws.send_text(json.dumps({"type": "ping"}))
    with pytest.raises(WebSocketDisconnect) as e:
        with client.websocket_connect(f"/ws/{sid}", subprotocols=["directact.v1", token],
                                      headers={"Origin": "https://evil.example"}) as ws:
            ws.receive_text()
    assert e.value.code == 4003
    with pytest.raises(WebSocketDisconnect) as e:
        with client.websocket_connect(f"/ws/{sid}", subprotocols=["directact.v1", "not-a-token"]) as ws:
            ws.receive_text()
    assert e.value.code == 4001
    with client.websocket_connect(f"/ws/{sid}", headers={"Origin": "http://127.0.0.1:5173"},
                                  subprotocols=["directact.v1", token]):
        pass


def test_oversized_chat_message_is_refused(client):
    token = _register(client)[0].json()["token"]
    sid = _session(client, token)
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
