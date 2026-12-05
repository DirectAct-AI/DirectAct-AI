"""
Actions API Routes — Phases 2–4
=================================
REST endpoints for action logs, approval gates, and execution triggers.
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
from app.models.models import ActionLog, ActionStatus, Session as SessionModel, User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/actions", tags=["actions"])


class ActionResponse(BaseModel):
    id: str
    session_id: str
    action_type: str
    description: str
    command: str
    status: str
    threat_level: str
    requires_approval: bool
    result: dict
    error_message: str
    duration_ms: float
    created_at: datetime
    completed_at: Optional[datetime] = None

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
    sess = await db.execute(select(SessionModel).where(SessionModel.id == session_id))
    session = sess.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    # FIX: prevent cross-user action reads/approvals
    if session.user_id != str(current_user.id):
        raise HTTPException(status_code=403, detail="Access denied")
    return session


@router.get("/{session_id}", response_model=List[ActionResponse])
async def get_actions(
    session_id: str,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get action logs for a session — requires ownership."""
    await _get_owned_session(session_id, db, current_user)

    result = await db.execute(
        select(ActionLog)
        .where(ActionLog.session_id == session_id)
        .order_by(desc(ActionLog.created_at))
        .limit(limit)
    )
    actions = result.scalars().all()
    return [
        ActionResponse(
            id=a.id,
            session_id=a.session_id,
            action_type=a.action_type,
            description=a.description,
            command=a.command,
            status=a.status.value,
            threat_level=a.threat_level.value,
            requires_approval=a.requires_approval,
            result=a.result or {},
            error_message=a.error_message or "",
            duration_ms=a.duration_ms or 0.0,
            created_at=a.created_at,
            completed_at=a.completed_at,
        )
        for a in actions
    ]


@router.get("/pending/{session_id}")
async def get_pending_approvals(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get all actions awaiting human approval for a session — requires ownership."""
    await _get_owned_session(session_id, db, current_user)

    result = await db.execute(
        select(ActionLog)
        .where(ActionLog.session_id == session_id)
        .where(ActionLog.status == ActionStatus.AWAITING_APPROVAL)
        .order_by(ActionLog.created_at)
    )
    actions = result.scalars().all()
    return [
        {
            "id": a.id,
            "action_type": a.action_type,
            "description": a.description,
            "command": a.command[:500],
            "threat_level": a.threat_level.value,
            "created_at": a.created_at.isoformat(),
        }
        for a in actions
    ]
