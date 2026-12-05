"""
Chat Routes — message history.
Messages are sent and streamed over the WebSocket (/ws/{session_id}).
All endpoints require JWT authentication and verify session ownership.
"""
import logging
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from app.core.database import get_db
from app.core.auth_utils import get_current_user
from app.models.models import Message, MessageRole, Session as SessionModel, User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["chat"])


class MessageResponse(BaseModel):
    id: str
    session_id: str
    role: str
    content: str
    created_at: datetime
    tokens_used: int = 0

    model_config = {"from_attributes": True}


async def _get_owned_session(
    session_id: str,
    db: AsyncSession,
    current_user: User,
) -> SessionModel:
    """
    Load a session and verify the requesting user owns it.
    Raises HTTP 404 if not found, HTTP 403 if owned by another user.
    """
    sess_result = await db.execute(
        select(SessionModel).where(SessionModel.id == session_id)
    )
    session = sess_result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    # FIX: prevent cross-user message reads/writes
    if session.user_id != str(current_user.id):
        raise HTTPException(status_code=403, detail="Access denied")
    return session


@router.get("/{session_id}/messages", response_model=List[MessageResponse])
async def get_messages(
    session_id: str,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve message history for a session — authenticated & owned by caller."""
    # FIX: verifies ownership before loading messages
    await _get_owned_session(session_id, db, current_user)

    result = await db.execute(
        select(Message)
        .where(Message.session_id == session_id)
        .order_by(Message.created_at)
        .limit(limit)
    )
    messages = result.scalars().all()
    return [
        MessageResponse(
            id=m.id,
            session_id=m.session_id,
            role=m.role.value,
            content=m.content,
            created_at=m.created_at,
            tokens_used=m.tokens_used,
        )
        for m in messages
    ]
