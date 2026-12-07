"""AI voice (text-to-speech) for Direct Act.

Speech is generated on the server with the Gemini API speech-generation models, using the same
Gemini API key as the rest of Direct Act (the key never reaches the browser). The browser asks for
one segment at a time and plays real audio; see frontend/src/lib/speech.js.

Design notes
- One original "Direct Act" voice identity: a prebuilt Gemini voice plus a short delivery style
  (clear, calm, measured, like a professional Indian public-address announcement). No real person's
  voice or recording is cloned or reused.
- Language: the TTS models detect the language from the text; we also detect it ourselves
  (Marathi / Hindi / Indian English / other) so the UI can label it and the browser fallback can
  pick a matching system voice. Text is never translated for speech.
- Long messages are split at sentence boundaries into segments; nothing is truncated silently.
- Generated audio is kept only in a small in-memory cache (per user, a few minutes) to make
  replays instant. It is never written to the database or disk.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import io
import logging
import re
import time
import wave
from collections import OrderedDict
from dataclasses import dataclass
from typing import Optional

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"

# The delivery style sent with every request. Short on purpose (the model reads long style text as
# instructions to over-act). Describes delivery only, not a person.
DIRECT_ACT_STYLE = ("clear, calm and warm; measured, well-paced delivery like a professional Indian "
                    "public-address announcement; friendly and confident, never dramatic")

# Prebuilt voices offered in Settings. Names are the provider's; descriptions are ours.
VOICES: dict[str, str] = {
    "Sulafat": "Warm",
    "Kore": "Firm and clear",
    "Achird": "Friendly",
    "Erinome": "Clear",
    "Iapetus": "Clear, lower",
    "Schedar": "Even",
    "Charon": "Informative",
    "Aoede": "Breezy",
}

LANGS = {"auto", "mr-IN", "hi-IN", "en-IN"}
# The free Gemini tier allows ~10 speech requests per model per day, so segments are large (fewer requests); with
# billing enabled they can be smaller for a faster start (TTS_SEGMENT_CHARS / TTS_FIRST_SEGMENT_CHARS).
SEGMENT_CHARS = settings.tts_segment_chars            # ~45-60 s of speech per segment
FIRST_SEGMENT_CHARS = settings.tts_first_segment_chars  # first segment shorter so audio starts sooner
MAX_TOTAL_CHARS = 12_000      # a very long answer is still read fully up to this size, in segments
_CACHE_BYTES = 40 * 1024 * 1024
_CACHE_TTL_S = 15 * 60


class VoiceUnavailable(Exception):
    """The AI voice provider cannot produce audio right now (not configured, quota, network)."""

    def __init__(self, message: str, retry_after: Optional[float] = None, code: str = "unavailable"):
        super().__init__(message)
        self.retry_after = retry_after
        self.code = code


# ── speech-safe text ────────────────────────────────────────────────────────────────────────────────
_CODE_BLOCK = re.compile(r"```.*?```", re.S)
_INLINE_CODE = re.compile(r"`([^`\n]{1,80})`")
_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]+)\]\((?:[^)]*)\)")
_URL = re.compile(r"https?://([^/\s)]+)[^\s)]*")
_HTML = re.compile(r"<[^>\n]{1,200}>")
_EMOJI = re.compile("[\U0001F000-\U0001FAFF⌀-⏿☀-➿️‍⭐⬆↔-⇿]")
_TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{2,}.*$", re.M)


def speech_text(markdown: str) -> str:
    """Turn a chat reply (Markdown) into what a person would read aloud: same words and details,
    without formatting symbols, raw HTML, code or full URLs."""
    t = markdown or ""
    t = _CODE_BLOCK.sub(" (code omitted) ", t)
    t = _IMAGE.sub(lambda m: m.group(1), t)
    t = _LINK.sub(lambda m: m.group(1), t)
    t = _URL.sub(lambda m: m.group(1).removeprefix("www."), t)
    t = _INLINE_CODE.sub(lambda m: m.group(1), t)
    t = _HTML.sub(" ", t)
    t = _TABLE_RULE.sub("", t)
    t = _EMOJI.sub("", t)
    lines = []
    for line in t.splitlines():
        line = re.sub(r"^\s{0,3}#{1,6}\s+", "", line)            # headings
        line = re.sub(r"^\s*>\s?", "", line)                      # quotes
        line = re.sub(r"^\s*(?:[-*+•]|\d+[.)])\s+", "", line)     # list markers
        line = line.replace("|", ", ").strip(" ,")
        line = re.sub(r"(\*\*|__|\*|_|~~)(?=\S)(.+?)(?<=\S)\1", r"\2", line)   # emphasis
        line = line.replace("**", "").replace("__", "")
        if line.strip():
            # A line without its own ending punctuation still ends a thought when spoken.
            lines.append(line.strip() if re.search(r"[.!?।:;,…]$", line.strip()) else line.strip() + ".")
    t = " ".join(lines)
    t = re.sub(r"[ \t]{2,}", " ", t).strip()
    return t


# ── language ───────────────────────────────────────────────────────────────────────────────────────
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_LATIN = re.compile(r"[A-Za-z]")
# Common words that tell Marathi and Hindi apart (both use Devanagari).
_MR_WORDS = {"आहे", "आहेत", "नाही", "मी", "तुम्ही", "तुमचा", "तुमची", "तुमचे", "आणि", "करू", "करा", "केले", "झाले",
             "मला", "हवी", "हवे", "होते", "आता", "कृपया", "पाठवू", "का", "तयार", "येथे", "इथे", "आपण", "आम्ही", "काय",
             "म्हणून", "पण", "सुरू", "पूर्ण", "माझे", "माझा", "तुमच्या", "साठी", "मध्ये", "वर", "ला", "चा", "ची", "चे"}
_HI_WORDS = {"है", "हैं", "नहीं", "मैं", "आप", "आपका", "आपकी", "आपके", "और", "कर", "करें", "किया", "हुआ", "मुझे",
             "चाहिए", "था", "थी", "अब", "भेजूँ", "भेजें", "क्या", "यहाँ", "हम", "लेकिन", "शुरू", "मेरा", "मेरी",
             "के", "की", "का", "में", "पर", "को", "से", "लिए", "हूँ", "हो", "रहा", "रही"}


def detect_language(text: str) -> str:
    """mr-IN, hi-IN, en-IN or 'other' (any other script; the TTS model still detects it)."""
    deva = len(_DEVANAGARI.findall(text))
    latin = len(_LATIN.findall(text))
    letters = sum(1 for ch in text if ch.isalpha())
    if deva and deva >= max(1, letters) * 0.25:
        words = re.findall(r"[ऀ-ॿ]+", text)
        mr = sum(w in _MR_WORDS for w in words) + 2 * text.count("ळ") + 2 * text.count("ॲ")
        hi = sum(w in _HI_WORDS for w in words)
        return "mr-IN" if mr > hi else "hi-IN"
    if latin and latin >= letters * 0.6:
        return "en-IN"
    return "other" if letters else "en-IN"


_LANG_NAME = {"mr-IN": "Marathi", "hi-IN": "Hindi", "en-IN": "Indian English"}


def style_for(lang: str) -> str:
    if lang in _LANG_NAME:
        accent = "natural native pronunciation" if lang != "en-IN" else "a clear Indian English accent"
        return f"{DIRECT_ACT_STYLE}; {accent}"
    return DIRECT_ACT_STYLE


# ── segmentation ───────────────────────────────────────────────────────────────────────────────────
_SENTENCE_END = re.compile(r"(?<=[.!?।…])\s+")


def _split_long(sentence: str, limit: int) -> list[str]:
    """Split one over-long sentence into near-equal pieces at commas or spaces (no tiny leftovers)."""
    import math
    n = math.ceil(len(sentence) / limit)
    pieces, rest = [], sentence
    while n > 1:
        target = len(rest) // n
        lo, hi = max(1, target - 60), min(len(rest) - 1, target + 40)
        commas = [i + 1 for i in range(lo, hi) if rest.startswith(", ", i)]
        spaces = [i for i in range(lo, hi) if rest[i] == " "]
        cands = commas or spaces
        cut = min(cands, key=lambda i: abs(i - target)) if cands else target
        pieces.append(rest[:cut].strip())
        rest = rest[cut:].strip()
        n -= 1
    pieces.append(rest)
    return [p for p in pieces if p]


def segments(text: str, limit: int = SEGMENT_CHARS, first_limit: int = FIRST_SEGMENT_CHARS) -> list[str]:
    """Split at sentence boundaries into chunks of at most ~limit chars (never mid-word). The first chunk
    usually holds only the opening sentence(s), up to ~first_limit chars, so audio starts quickly; the browser
    fetches the next chunk while the first one plays. A short opening ("Hello!") is never a chunk on its own."""
    truncated = len(text) > MAX_TOTAL_CHARS
    if truncated:
        cut = text.rfind(" ", 0, MAX_TOTAL_CHARS)
        text = text[:cut if cut > 0 else MAX_TOTAL_CHARS]
    first_limit = min(first_limit, limit)
    sentences: list[str] = []
    for sentence in _SENTENCE_END.split(text):
        sentence = sentence.strip()
        if sentence:
            sentences.extend(_split_long(sentence, limit) if len(sentence) > limit else [sentence])
    out: list[str] = []
    cur = ""
    for sentence in sentences:
        cap = limit if out else first_limit
        if cur and len(cur) + 1 + len(sentence) > cap and (out or len(cur) >= 60):
            out.append(cur)
            cur = sentence
        else:
            cur = f"{cur} {sentence}".strip()
        if not out and len(cur) > first_limit and len(cur) >= 60:
            out.append(cur)
            cur = ""
    if cur:
        if out and len(cur) < 40 and len(out[-1]) + 1 + len(cur) <= limit * 1.25:
            out[-1] = f"{out[-1]} {cur}"          # no tiny last chunk
        else:
            out.append(cur)
    if truncated:
        out.append("This message continues on screen; the rest is too long to read aloud.")
    return out


# ── audio checks ───────────────────────────────────────────────────────────────────────────────────
@dataclass
class AudioInfo:
    sample_rate: int
    channels: int
    sample_width: int
    duration_s: float


def validate_wav(data: bytes) -> AudioInfo:
    """Raise ValueError unless data is a playable PCM WAV with real (non-empty) audio."""
    if len(data) < 64 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("not a WAV file")
    with wave.open(io.BytesIO(data)) as w:
        info = AudioInfo(w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes() / max(1, w.getframerate()))
    if not (8000 <= info.sample_rate <= 48000) or info.channels not in (1, 2) or info.duration_s < 0.2:
        raise ValueError(f"unexpected audio ({info})")
    return info


def pcm_to_wav(pcm: bytes, rate: int = 24000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


# ── provider ───────────────────────────────────────────────────────────────────────────────────────
def _api_keys() -> list[str]:
    keys = [k.strip() for k in (settings.gemini_api_keys or "").split(",") if k.strip()]
    if settings.gemini_api_key and settings.gemini_api_key.strip() not in keys:
        keys.append(settings.gemini_api_key.strip())
    return keys


def _retry_after(resp: httpx.Response) -> Optional[float]:
    """Seconds until the provider accepts requests again ("retryDelay": "12s", or "retry in 20h6m58s")."""
    try:
        for d in resp.json().get("error", {}).get("details", []) or []:
            delay = d.get("retryDelay")
            if delay:
                return float(str(delay).rstrip("s"))
    except Exception:
        pass
    m = re.search(r"retry in ((?:\d+h)?(?:\d+m)?(?:[\d.]+s)?)", resp.text, re.I)
    if not m or not m.group(1):
        return None
    total = 0.0
    for num, unit in re.findall(r"([\d.]+)([hms])", m.group(1)):
        total += float(num) * {"h": 3600, "m": 60, "s": 1}[unit]
    return total or None


def _daily_limit(resp: httpx.Response) -> bool:
    return "per day" in resp.text.lower()


def _find_audio(obj) -> Optional[dict]:
    if isinstance(obj, dict):
        if obj.get("type") == "audio" and obj.get("data"):
            return obj
        for v in obj.values():
            hit = _find_audio(v)
            if hit:
                return hit
    elif isinstance(obj, list):
        for v in obj:
            hit = _find_audio(v)
            if hit:
                return hit
    return None


def _quota_message(wait: Optional[float]) -> str:
    when = ""
    if wait:
        h, m = int(wait // 3600), int(wait % 3600 // 60)
        when = f" It resets in about {h} h {m} min." if h else f" It resets in about {max(1, m)} min."
    return ("Today's AI voice quota for this Gemini API key is used up (the free tier allows only a few voice "
            "requests per day)." + when)


class GeminiSpeech:
    """Gemini API speech generation (Interactions API). Tries the configured model, then the
    lighter fallback model when the first is rate-limited or unavailable."""

    def __init__(self) -> None:
        self._client: Optional[httpx.AsyncClient] = None
        self._blocked_until: dict[str, float] = {}   # model → monotonic time its quota resets

    @property
    def configured(self) -> bool:
        return settings.tts_enabled and bool(_api_keys())

    def models(self) -> list[str]:
        return [m for m in dict.fromkeys([settings.tts_model, settings.tts_fallback_model]) if m]

    async def synthesize(self, text: str, voice: str, style: str) -> tuple[bytes, str]:
        try:
            return await self._synthesize_once(text, voice, style)
        except VoiceUnavailable as e:
            # A short per-minute quota wait is worth it (the person is waiting for this audio anyway).
            if e.code == "rate_limited" and e.retry_after is not None and e.retry_after <= 10:
                await asyncio.sleep(e.retry_after + 0.5)
                return await self._synthesize_once(text, voice, style)
            raise

    async def _synthesize_once(self, text: str, voice: str, style: str) -> tuple[bytes, str]:
        if not settings.tts_enabled:
            raise VoiceUnavailable("AI voice is turned off on this server (TTS_ENABLED=false).", code="disabled")
        keys = _api_keys()
        if not keys:
            raise VoiceUnavailable("AI voice needs a Gemini API key on the server.", code="not_configured")
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0))
        last: VoiceUnavailable = VoiceUnavailable("The AI voice service did not answer.")
        now = time.monotonic()
        models = [m for m in self.models() if self._blocked_until.get(m, 0) <= now]
        if not models:
            wait = min(self._blocked_until.values()) - now
            raise VoiceUnavailable(_quota_message(wait), wait, "quota_exhausted")
        for model in models:
            for key in keys:
                body = {
                    "model": model,
                    "input": [{"type": "user_input", "content": [{
                        "type": "text", "text": text,
                        "annotations": [{"type": "speech_metadata", "style": style}]}]}],
                    "response_format": {"type": "audio"},
                    "generation_config": {"speech_config": [{"voice": voice}]},
                }
                try:
                    resp = await self._client.post(INTERACTIONS_URL, json=body, headers={"x-goog-api-key": key})
                except httpx.HTTPError as e:
                    last = VoiceUnavailable(f"Could not reach the AI voice service ({type(e).__name__}).", code="network")
                    continue
                if resp.status_code == 200:
                    audio = _find_audio(resp.json())
                    if not audio:
                        last = VoiceUnavailable("The AI voice service returned no audio.", code="empty")
                        continue
                    data = base64.b64decode(audio["data"])
                    mime = str(audio.get("mime_type") or "audio/wav")
                    if "l16" in mime or "pcm" in mime:
                        data = pcm_to_wav(data)
                    return data, model
                if resp.status_code == 429:
                    wait = _retry_after(resp)
                    if _daily_limit(resp) or (wait or 0) > 120:
                        # Daily quota: stop asking this model until it resets (saves time on every click).
                        if len(keys) == 1 and wait:
                            self._blocked_until[model] = time.monotonic() + wait
                        last = VoiceUnavailable(_quota_message(wait), wait, "quota_exhausted")
                    else:
                        last = VoiceUnavailable("The AI voice quota is used up for the moment.", wait, "rate_limited")
                elif resp.status_code in (401, 403):
                    last = VoiceUnavailable("The Gemini API key was not accepted for speech generation.", code="auth")
                elif resp.status_code in (400, 404):
                    # Model not available for this key / request shape changed: try the next model.
                    logger.warning("TTS model %s refused the request (%s)", model, resp.status_code)
                    last = VoiceUnavailable(f"The speech model {model} is not available for this key.", code="model")
                    break
                else:
                    last = VoiceUnavailable(f"The AI voice service failed ({resp.status_code}).", code="provider")
        raise last


@dataclass
class _Entry:
    audio: bytes
    model: str
    at: float


class VoiceService:
    def __init__(self, provider: Optional[GeminiSpeech] = None) -> None:
        self.provider = provider or GeminiSpeech()
        self._cache: "OrderedDict[str, _Entry]" = OrderedDict()
        self._size = 0
        self._inflight: dict[str, asyncio.Future] = {}

    def _evict(self) -> None:
        now = time.monotonic()
        for k in [k for k, e in self._cache.items() if now - e.at > _CACHE_TTL_S]:
            self._size -= len(self._cache.pop(k).audio)
        while self._size > _CACHE_BYTES and self._cache:
            _, e = self._cache.popitem(last=False)
            self._size -= len(e.audio)

    async def speak(self, user_id: str, text: str, voice: str, lang: str) -> tuple[bytes, str, AudioInfo]:
        """Audio for one segment of text. Identical concurrent requests share one provider call."""
        voice = voice if voice in VOICES else settings.tts_voice
        style = style_for(lang)
        key = hashlib.sha256(f"{user_id}\0{voice}\0{style}\0{text}".encode()).hexdigest()
        self._evict()
        hit = self._cache.get(key)
        if hit:
            self._cache.move_to_end(key)
            return hit.audio, hit.model, validate_wav(hit.audio)
        if key in self._inflight:
            audio, model = await asyncio.shield(self._inflight[key])
            return audio, model, validate_wav(audio)
        fut: asyncio.Future = asyncio.get_running_loop().create_future()
        self._inflight[key] = fut
        try:
            audio, model = await self.provider.synthesize(text, voice, style)
            try:
                info = validate_wav(audio)
            except ValueError as e:
                raise VoiceUnavailable(f"The AI voice service returned unusable audio ({e}).", code="bad_audio")
            self._cache[key] = _Entry(audio, model, time.monotonic())
            self._size += len(audio)
            fut.set_result((audio, model))
            return audio, model, info
        except BaseException as e:
            if not fut.done():
                fut.set_exception(e)
                fut.exception()        # mark retrieved: waiters re-raise it themselves
            raise
        finally:
            self._inflight.pop(key, None)


voice_service = VoiceService()
