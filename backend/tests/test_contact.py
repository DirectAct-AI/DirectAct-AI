"""Public Contact endpoint: validation, origin check, honeypot, timing, rate limit, storage."""
import asyncio
import os
import tempfile

_TMP = tempfile.mkdtemp(prefix="directact-contact-")
os.environ.setdefault("DATABASE_URL", f"sqlite+aiosqlite:///{_TMP}/contact.db")
os.environ.setdefault("GEMINI_API_KEY", "")
os.environ.setdefault("OPENAI_API_KEY", "")
os.environ.setdefault("AUDIT_LOG_PATH", f"{_TMP}/audit.log")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.core.database import AsyncSessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models.contact import ContactMessage  # noqa: E402

URL = "/api/v1/contact"
GOOD = {"name": "Test Person", "email": "Person@Example.com", "topic": "feedback",
        "message": "The voice replies worked well for me.", "website": "", "elapsed_ms": 9000}


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _stored(marker: str):
    async def q():
        async with AsyncSessionLocal() as db:
            rows = (await db.execute(select(ContactMessage).where(ContactMessage.message.contains(marker)))).scalars().all()
            return rows
    return asyncio.run(q())


def test_valid_message_is_stored(client):
    body = dict(GOOD, message="Stored marker alpha: thanks for the project.")
    r = client.post(URL, json=body, headers={"Origin": "http://testserver", "Sec-Fetch-Site": "same-origin"})
    assert r.status_code == 202 and r.json() == {"status": "received"}
    rows = _stored("Stored marker alpha")
    assert len(rows) == 1 and rows[0].email == "person@example.com" and rows[0].topic == "feedback"


@pytest.mark.parametrize("patch", [
    {"name": ""}, {"email": "not-an-email"}, {"topic": "sales"}, {"message": "short"},
    {"message": "x" * 4001}, {"message": "see http://a.test http://b.test http://c.test http://d.test now"},
])
def test_invalid_input_is_rejected(client, patch):
    assert client.post(URL, json=dict(GOOD, **patch)).status_code == 422


def test_cross_origin_is_refused(client):
    assert client.post(URL, json=GOOD, headers={"Origin": "https://evil.test"}).status_code == 403
    assert client.post(URL, json=GOOD, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403


def test_honeypot_and_too_fast_are_accepted_but_not_stored(client):
    r1 = client.post(URL, json=dict(GOOD, message="Bot marker beta honeypot.", website="http://spam.test"))
    r2 = client.post(URL, json=dict(GOOD, message="Bot marker beta too fast.", elapsed_ms=500))
    assert r1.status_code == 202 and r2.status_code == 202
    assert _stored("Bot marker beta") == []


def test_rate_limited_per_ip(client):
    codes = [client.post(URL, json=dict(GOOD, message=f"Rate limit message number {i}.")).status_code for i in range(6)]
    assert codes[:5] == [202] * 5 and codes[5] == 429


def test_control_characters_are_stripped(client):
    client.post(URL, json=dict(GOOD, message="Ctrl marker gamma\x00\x07 clean text here."))
    rows = _stored("Ctrl marker gamma")
    assert rows and "\x00" not in rows[0].message and "\x07" not in rows[0].message
