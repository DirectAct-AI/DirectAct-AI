"""AI voice: speech-safe text, language detection, segmentation, the authenticated /voice API
(ownership, interventions, errors, fallback data) with a fake provider, and an opt-in live check
against the real Gemini speech models (DIRECTACT_LIVE_AI=1)."""
import asyncio
import os
import tempfile
import time
import uuid
from datetime import datetime

_TMP = tempfile.mkdtemp(prefix="directact-voice-")
os.environ.setdefault("DATABASE_URL", f"sqlite+aiosqlite:///{_TMP}/voice.db")
os.environ.setdefault("AUDIT_LOG_PATH", f"{_TMP}/audit.log")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services import voice_service as vs  # noqa: E402
from app.services.voice_service import (  # noqa: E402
    VoiceService, VoiceUnavailable, detect_language, pcm_to_wav, segments, speech_text, validate_wav,
)

LIVE = os.environ.get("DIRECTACT_LIVE_AI") == "1"


# ── pure functions ──────────────────────────────────────────────────────────────────────────────────
def test_speech_text_keeps_meaning_and_drops_markup():
    md = ("## Booking ready ✅\n\n**Hotel:** Sea View, *2 nights*\n- Total: ₹8,400\n- Check [the page](https://www.example.com/x?y=1)\n\n"
          "```js\nconsole.log(1)\n```\n<b>Done</b> see https://www.booking.test/abc")
    t = speech_text(md)
    assert "Booking ready" in t and "Hotel: Sea View, 2 nights" in t and "Total: ₹8,400" in t
    assert "the page" in t and "booking.test" in t
    for junk in ("**", "##", "```", "console.log", "<b>", "https://", "✅", "- "):
        assert junk not in t


@pytest.mark.parametrize("text,lang", [
    ("नमस्कार. तुमचा ईमेल तयार आहे. मी पाठवू का?", "mr-IN"),
    ("नमस्ते. आपका ईमेल तैयार है. क्या मैं भेजूँ?", "hi-IN"),
    ("Your email is ready. Shall I send it?", "en-IN"),
    ("तुमचा Gmail draft तयार आहे. Subject आहे Project update.", "mr-IN"),
    ("Bonjour, ça va", "en-IN"),
    ("こんにちは、準備ができました", "other"),
])
def test_language_detection(text, lang):
    assert detect_language(text) == lang


def test_segments_cover_everything_without_cutting_words():
    text = " ".join(f"Sentence number {i} has a few words in it." for i in range(80))
    parts = segments(text, 200)
    assert len(parts) > 5 and all(len(p) <= 200 for p in parts)
    assert " ".join(parts).split() == text.split()
    long_one = "word " * 300
    assert " ".join(segments(long_one, 100)).split() == long_one.split()


def test_wav_validation():
    good = pcm_to_wav(b"\x00\x01" * 24000)          # 1 s of 24 kHz mono 16-bit
    info = validate_wav(good)
    assert info.sample_rate == 24000 and info.channels == 1 and abs(info.duration_s - 1) < 0.01
    for bad in (b"", b"RIFF0000WAVEjunk", pcm_to_wav(b"\x00\x00" * 100)):
        with pytest.raises(ValueError):
            validate_wav(bad)


class FakeProvider:
    def __init__(self, fail=None):
        self.calls = []
        self.fail = fail
        self.configured = True

    async def synthesize(self, text, voice, style):
        self.calls.append((text, voice, style))
        await asyncio.sleep(0.01)
        if self.fail:
            raise self.fail
        return pcm_to_wav(b"\x10\x00" * 24000), "fake-tts"


async def test_cache_and_concurrent_requests_share_one_call():
    p = FakeProvider()
    svc = VoiceService(p)
    a, b = await asyncio.gather(svc.speak("u1", "Hello there.", "Erinome", "en-IN"),
                                svc.speak("u1", "Hello there.", "Erinome", "en-IN"))
    assert a[0] == b[0] and len(p.calls) == 1
    await svc.speak("u1", "Hello there.", "Erinome", "en-IN")
    assert len(p.calls) == 1                         # replay is served from memory
    await svc.speak("u2", "Hello there.", "Erinome", "en-IN")
    assert len(p.calls) == 2                         # never shared between users
    assert "Indian English" in p.calls[0][2] or "Indian" in p.calls[0][2]


# ── API ─────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def client(monkeypatch):
    fake = FakeProvider()
    monkeypatch.setattr(vs.voice_service, "provider", fake)
    vs.voice_service._cache.clear()
    vs.voice_service._size = 0
    with TestClient(app) as c:
        c.fake = fake
        yield c


def _user(c):
    r = c.post("/api/v1/auth/register", json={"name": "V", "email": f"v{time.time_ns()}@example.com",
                                              "password": "correct horse battery staple"})
    assert r.status_code in (200, 201), r.text
    c.cookies.clear()
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _message(c, h, content, role="assistant"):
    sid = c.post("/api/v1/sessions", json={"name": "t"}, headers=h).json()["id"]
    from app.core.database import AsyncSessionLocal
    from app.models.models import Message, MessageRole

    async def add():
        async with AsyncSessionLocal() as db:
            mid = str(uuid.uuid4())
            db.add(Message(id=mid, session_id=sid, role=MessageRole(role), content=content, created_at=datetime.utcnow()))
            await db.commit()
            return mid
    return asyncio.run(add())


def test_speaker_reads_exactly_the_selected_message(client):
    h = _user(client)
    m1 = _message(client, h, "✅ **Done.** Your email to Priya was sent.")
    _message(client, h, "A different reply that must not be read.")
    r = client.post("/api/v1/voice/speech", json={"source": "message", "id": m1}, headers=h)
    assert r.status_code == 200 and r.headers["content-type"] == "audio/wav"
    assert validate_wav(r.content).duration_s > 0.5
    assert r.headers["x-segment-count"] == "1" and r.headers["x-voice-lang"] == "en-IN"
    assert r.headers["cache-control"].startswith("no-store")
    assert client.fake.calls == [("Done. Your email to Priya was sent.", client.fake.calls[0][1], client.fake.calls[0][2])]


def test_marathi_message_is_detected_and_long_messages_are_segmented(client):
    h = _user(client)
    mr = _message(client, h, "नमस्कार. तुमचा ईमेल तयार आहे.")
    assert client.post("/api/v1/voice/speech", json={"source": "message", "id": mr}, headers=h).headers["x-voice-lang"] == "mr-IN"
    long = _message(client, h, " ".join(f"This is sentence {i} of a long answer about your booking." for i in range(60)))
    first = client.post("/api/v1/voice/speech", json={"source": "message", "id": long}, headers=h)
    n = int(first.headers["x-segment-count"])
    assert n > 1
    last = client.post("/api/v1/voice/speech", json={"source": "message", "id": long, "segment": n - 1}, headers=h)
    assert last.status_code == 200
    assert client.post("/api/v1/voice/speech", json={"source": "message", "id": long, "segment": n},
                       headers=h).status_code == 416


def test_other_users_messages_and_user_messages_cannot_be_spoken(client):
    owner, intruder = _user(client), _user(client)
    mid = _message(client, owner, "Private reply")
    assert client.post("/api/v1/voice/speech", json={"source": "message", "id": mid}, headers=intruder).status_code == 404
    mine = _message(client, owner, "my own words", role="user")
    assert client.post("/api/v1/voice/speech", json={"source": "message", "id": mine}, headers=owner).status_code == 422
    assert client.post("/api/v1/voice/speech", json={"source": "text", "text": "hi"}).status_code == 401
    assert client.fake.calls == []


def test_intervention_requests_are_spoken_only_for_their_user(client):
    from app.services.hitl_manager import InterventionRequest, hitl_manager
    owner, intruder = _user(client), _user(client)
    uid = client.get("/api/v1/auth/me", headers=owner).json()["id"]
    req = InterventionRequest.__new__(InterventionRequest)
    req.__dict__.update(dict(intervention_id="iv-test", user_id=uid, speak_text="I need your help with verification.",
                             message="long text"))
    hitl_manager._pending["iv-test"] = req
    try:
        r = client.post("/api/v1/voice/speech", json={"source": "intervention", "id": "iv-test"}, headers=owner)
        assert r.status_code == 200 and client.fake.calls[-1][0] == "I need your help with verification."
        assert client.post("/api/v1/voice/speech", json={"source": "intervention", "id": "iv-test"},
                           headers=intruder).status_code == 404
    finally:
        hitl_manager._pending.pop("iv-test", None)


def test_provider_failure_is_honest_and_carries_fallback_text(client, monkeypatch):
    h = _user(client)
    monkeypatch.setattr(vs.voice_service, "provider", FakeProvider(VoiceUnavailable("quota", 12, "rate_limited")))
    r = client.post("/api/v1/voice/speech", json={"source": "text", "text": "Please complete the verification."}, headers=h)
    assert r.status_code == 503 and r.headers["retry-after"] == "13"
    d = r.json()["detail"]
    assert d["code"] == "rate_limited" and d["speech_text"] == "Please complete the verification." and d["lang"] == "en-IN"


def test_voice_preferences_persist_per_user(client):
    a, b = _user(client), _user(client)
    assert client.get("/api/v1/voice/preferences", headers=a).json()["auto_announce"] is True
    saved = client.put("/api/v1/voice/preferences", headers=a, json={"enabled": True, "auto_announce": False,
                       "voice": "Sulafat", "language": "mr-IN", "rate": 0.9, "volume": 0.7}).json()
    assert saved["voice"] == "Sulafat" and saved["language"] == "mr-IN"
    assert client.get("/api/v1/voice/preferences", headers=a).json()["auto_announce"] is False
    assert client.get("/api/v1/voice/preferences", headers=b).json()["auto_announce"] is True
    bad = client.put("/api/v1/voice/preferences", headers=a, json={"voice": "SomeoneElse", "language": "xx"}).json()
    assert bad["voice"] is None and bad["language"] == "auto"
    client.post("/api/v1/voice/speech", json={"source": "text", "text": "Test."}, headers=a)
    assert client.fake.calls[-1][1] == "Erinome"     # a None preference falls back to the server default
    opts = client.get("/api/v1/voice/options", headers=a).json()
    assert opts["default_voice"] and "key" not in str(opts).lower().replace("keyboard", "")


def test_voice_requests_are_rate_limited(client):
    h = _user(client)
    codes = [client.post("/api/v1/voice/speech", json={"source": "text", "text": f"n {i}."}, headers=h).status_code
             for i in range(42)]
    assert codes.count(200) == 40 and codes[-1] == 429


# ── live (real Gemini speech models; opt-in) ───────────────────────────────────────────────────────
@pytest.mark.skipif(not LIVE, reason="set DIRECTACT_LIVE_AI=1 to call the real Gemini speech models")
@pytest.mark.parametrize("text,lang", [
    ("नमस्कार. मी डायरेक्ट ॲक्ट. तुमचा ईमेल तयार आहे.", "mr-IN"),
    ("नमस्ते. आपका ईमेल तैयार है.", "hi-IN"),
    ("Hello. Your email is ready to review.", "en-IN"),
    ("तुमचा Gmail draft तयार आहे. मी send करू का?", "mr-IN"),
])
async def test_live_gemini_speech(text, lang):
    svc = VoiceService()
    audio, model, info = await svc.speak("live", text, "Erinome", detect_language(text))
    assert detect_language(text) == lang
    assert info.sample_rate == 24000 and info.channels == 1 and info.duration_s > 1.0 and model.startswith("gemini")


def test_daily_quota_is_recognised_and_not_retried_on_every_click(monkeypatch):
    import httpx
    from app.services.voice_service import GeminiSpeech, _retry_after
    msg = ('{"error":{"message":"Rate limit exceeded for model gemini-3.8-flash-tts (limit: 10 requests per day on '
           'Free Tier). Please retry in 20h6m58s or upgrade your tier.","code":"too_many_requests"}}')
    r = httpx.Response(429, text=msg)
    assert _retry_after(r) == 20 * 3600 + 6 * 60 + 58
    assert _retry_after(httpx.Response(429, text="retry in 12.5s")) == 12.5

    calls = []

    class FakeClient:
        async def post(self, url, json, headers):
            calls.append(json["model"])
            return httpx.Response(429, text=msg)

    monkeypatch.setattr(vs.settings, "gemini_api_key", "k")
    monkeypatch.setattr(vs.settings, "gemini_api_keys", "")
    g = GeminiSpeech()
    g._client = FakeClient()

    async def go():
        for _ in range(3):
            with pytest.raises(VoiceUnavailable) as e:
                await g.synthesize("Hello.", "Erinome", "calm")
            assert e.value.code == "quota_exhausted" and "20 h" in str(e.value)
    asyncio.run(go())
    assert len(calls) == 2            # each model asked once; later clicks fail fast without a request
