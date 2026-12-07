"""Public Contact form endpoint.

The message is saved in this Direct Act server's database (table ``contact_messages``)
for the project team to read. Nothing is emailed or forwarded to third parties.

Spam protection: same-origin check, a hidden honeypot field, a minimum time on the
form, per-IP and global rate limits, strict length limits and control-character
stripping. Bot submissions get the same 202 answer as real ones, so they learn nothing.
"""
from __future__ import annotations

import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth_utils import origin_allowed
from app.core.database import get_db
from app.core.rate_limit import client_ip, enforce
from app.models.contact import ContactMessage

router = APIRouter(prefix="/contact", tags=["contact"])

TOPICS = ("feedback", "technical", "collaboration", "project", "other")
MIN_FILL_MS = 3000           # a person needs more than 3 s to fill the form
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _clean(value: str) -> str:
    return _CTRL.sub("", value).strip()


class ContactRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    topic: Literal["feedback", "technical", "collaboration", "project", "other"]
    message: str = Field(min_length=10, max_length=4000)
    website: str = Field(default="", max_length=200)     # honeypot: hidden from people, bots fill it
    elapsed_ms: int = Field(default=0, ge=0, le=86_400_000)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = " ".join(_clean(v).split())
        if not v:
            raise ValueError("Please enter your name.")
        return v

    @field_validator("message")
    @classmethod
    def _message(cls, v: str) -> str:
        v = _clean(v)
        if len(v) < 10:
            raise ValueError("Please write at least 10 characters.")
        if len(re.findall(r"https?://", v, flags=re.I)) > 3:
            raise ValueError("Please include no more than three links.")
        return v


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def submit_contact(body: ContactRequest, request: Request, db: AsyncSession = Depends(get_db)):
    if not origin_allowed(request.headers.get("origin"), request.headers.get("host")):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Request origin not allowed")
    if request.headers.get("sec-fetch-site") not in (None, "same-origin", "none"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Cross-site request refused")

    enforce(f"contact:{client_ip(request)}", limit=5, window_s=3600,
            message="You have sent several messages already. Please try again in an hour.")
    enforce("contact:global", limit=300, window_s=86400,
            message="The contact form is busy. Please try again later.")

    if body.website or body.elapsed_ms < MIN_FILL_MS:
        return {"status": "received"}          # silently dropped: looks the same to a bot

    db.add(ContactMessage(topic=body.topic, name=body.name, email=str(body.email).lower(), message=body.message))
    await db.flush()
    return {"status": "received"}
