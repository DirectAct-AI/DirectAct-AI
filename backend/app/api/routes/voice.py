"""AI voice routes.

POST /voice/speech  → one segment of real AI speech (audio/wav) for an assistant message the caller owns,
                      a pending Human-in-the-Loop request addressed to the caller, or short text the caller
                      sends (e.g. the voice test in Settings, or a notice that was not saved).
GET  /voice/options → voices, languages and whether the AI voice is configured (no secrets).
GET/PUT /voice/preferences → the caller's voice settings (stored per user).

All routes need a signed-in user (cookie + CSRF for POST/PUT). Audio is sent with Cache-Control:
no-store and is never written to disk or the database.
"""
from __future__ import annotations

import json
import logging
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth_utils import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import enforce
from app.models.models import Message, MessageRole, Session as SessionModel, User
from app.models.preferences import VoicePreference
from app.services.voice_service import (
    LANGS, VOICES, VoiceUnavailable, detect_language, segments, speech_text, voice_service,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/voice", tags=["voice"])

MAX_DIRECT_TEXT = 4000

DEFAULT_PREFS = {
    "enabled": True,              # speaker buttons + announcements allowed at all
    "auto_announce": True,        # speak Human-in-the-Loop requests automatically
    "voice": None,                # None → server default
    "language": "auto",           # auto | mr-IN | hi-IN | en-IN
    "rate": 1.0,
    "volume": 1.0,
    "browser_fallback": True,     # use the browser's own voice when the AI voice is unavailable
}


class SpeechRequest(BaseModel):
    source: Literal["message", "intervention", "text"]
    id: Optional[str] = Field(default=None, max_length=64)
    text: Optional[str] = Field(default=None, max_length=MAX_DIRECT_TEXT)
    segment: int = Field(default=0, ge=0, le=200)
    voice: Optional[str] = Field(default=None, max_length=40)
    language: Optional[str] = Field(default=None, max_length=8)


class Preferences(BaseModel):
    enabled: bool = True
    auto_announce: bool = True
    voice: Optional[str] = Field(default=None, max_length=40)
    language: str = Field(default="auto", max_length=8)
    rate: float = Field(default=1.0, ge=0.5, le=2.0)
    volume: float = Field(default=1.0, ge=0.0, le=1.0)
    browser_fallback: bool = True


async def _source_text(req: SpeechRequest, user: User, db: AsyncSession) -> str:
    if req.source == "message":
        if not req.id:
            raise HTTPException(422, "Message id is required")
        msg = await db.get(Message, req.id)
        if msg is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found")
        sess = await db.get(SessionModel, msg.session_id)
        if sess is None or sess.user_id != str(user.id):
            # Same answer as "not found": do not reveal that another user's message exists.
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Message not found")
        if msg.role != MessageRole.ASSISTANT:
            raise HTTPException(422, "Only Direct Act's replies can be read aloud")
        return msg.content
    if req.source == "intervention":
        from app.services.hitl_manager import hitl_manager
        item = hitl_manager.get(req.id or "")
        if item is None or item.user_id != str(user.id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found")
        return item.speak_text or item.message
    if not req.text or not req.text.strip():
        raise HTTPException(422, "Text is required")
    return req.text


async def _prefs(db: AsyncSession, user_id: str) -> dict:
    row = await db.get(VoicePreference, user_id)
    prefs = dict(DEFAULT_PREFS)
    if row:
        try:
            prefs.update({k: v for k, v in json.loads(row.settings_json or "{}").items() if k in DEFAULT_PREFS})
        except ValueError:
            pass
    return prefs


@router.post("/speech")
async def speech(req: SpeechRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    # Generous for normal listening, firm against runaway clients (each call may cost provider quota).
    enforce(f"tts:{user.id}", 40, 60, "Too many voice requests. Please wait a moment.")
    raw = await _source_text(req, user, db)
    text = speech_text(raw)
    if not text:
        raise HTTPException(422, "This message has nothing to read aloud")
    parts = segments(text)
    if req.segment >= len(parts):
        raise HTTPException(416, "No such segment")
    prefs = await _prefs(db, str(user.id))
    lang = req.language if req.language in LANGS else prefs.get("language", "auto")
    if lang == "auto":
        lang = detect_language(text)
    voice = req.voice if req.voice in VOICES else (prefs.get("voice") if prefs.get("voice") in VOICES else settings.tts_voice)
    try:
        audio, model, info = await voice_service.speak(str(user.id), parts[req.segment], voice, lang)
    except VoiceUnavailable as e:
        headers = {"Retry-After": str(int(e.retry_after) + 1)} if e.retry_after else None
        logger.info("AI voice unavailable for user %s: %s", user.id, e.code)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail={"code": e.code, "message": str(e), "lang": lang,
                                    "speech_text": parts[req.segment], "segments": len(parts)},
                            headers=headers)
    return Response(content=audio, media_type="audio/wav", headers={
        "Cache-Control": "no-store, private",
        "X-Segment-Index": str(req.segment),
        "X-Segment-Count": str(len(parts)),
        "X-Voice-Lang": lang,
        "X-Voice-Name": voice,
        "X-Voice-Model": model,
        "X-Audio-Duration": f"{info.duration_s:.2f}",
        "X-Speech-Text": _header_safe(parts[req.segment]),
    })


def _header_safe(s: str) -> str:
    from urllib.parse import quote
    return quote(s[:600], safe=" .,!?'-")


@router.get("/options")
async def options(user: User = Depends(get_current_user)):
    from app.services.voice_service import voice_service as vs
    return {
        "ai_voice_available": vs.provider.configured,
        "provider": "Gemini API speech generation",
        "model": settings.tts_model,
        "fallback_model": settings.tts_fallback_model,
        "default_voice": settings.tts_voice,
        "voices": [{"id": k, "label": v} for k, v in VOICES.items()],
        "languages": [{"id": "auto", "label": "Match the message"}, {"id": "mr-IN", "label": "Marathi (India)"},
                      {"id": "hi-IN", "label": "Hindi (India)"}, {"id": "en-IN", "label": "English (India)"}],
        "privacy": ("When you play a message, its text is sent from the Direct Act server to Google's Gemini API to "
                    "create the audio. The audio is not saved."),
    }


@router.get("/preferences")
async def get_preferences(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await _prefs(db, str(user.id))


@router.put("/preferences")
async def put_preferences(body: Preferences, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    data = body.model_dump()
    if data["voice"] not in VOICES:
        data["voice"] = None
    if data["language"] not in LANGS:
        data["language"] = "auto"
    row = await db.get(VoicePreference, str(user.id))
    if row is None:
        row = VoicePreference(user_id=str(user.id))
        db.add(row)
    row.settings_json = json.dumps(data)
    await db.commit()
    return data
