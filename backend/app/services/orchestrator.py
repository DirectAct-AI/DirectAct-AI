"""
Execution Orchestrator — browser-only pipeline
===============================================
Central coordinator for a user instruction.

Data flow:
  User input → TaskRouter (web | query) → MalwareGuard (intent screening)
    → web_engine (browser agent) → typed events → WebSocket → UI

Desktop/OS automation was removed (browser-only architecture). Typed
intervention / approval handling is provided by the Human-in-the-Loop manager
(see .directact/IMPLEMENTATION_PLAN.md, Phase 2+).

Security guarantee:
  The Orchestrator does NOT contain security logic. Security is entirely within
  MalwareGuard; every task passes through it before execution.
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.action_vocabulary import ActionPlan, OpenURL
from app.schemas.events import (
    EventType, TaskStartedEvent, TaskCompletedEvent, TaskFailedEvent,
)
from app.services.security_guard import MalwareGuard, GuardContext, PipelineResult
from app.services.task_router import task_router, TaskType
from app.core.websocket_manager import manager

logger = logging.getLogger(__name__)

malware_guard = MalwareGuard()


class ExecutionMode(str, Enum):
    AUTONOMOUS = "autonomous"       # Auto-execute routine actions; guard still runs
    HUMAN_IN_LOOP = "hitl"         # Require approval at every step boundary


# ──────────────────────────────────────────────────────────────────────────────
# Orchestrator Result
# ──────────────────────────────────────────────────────────────────────────────

class OrchestratorResult:
    def __init__(
        self,
        action_id: str,
        status: str,
        task_type: str = "query",
        intent: str = "",
        confidence: float = 1.0,
        routing_method: str = "rule_based",
        threat_level: str = "none",
        requires_approval: bool = False,
        parameters: dict = None,
        block_reason: str = "",
        plan: Optional[ActionPlan] = None,
        output: str = "",
    ):
        self.action_id = action_id
        self.status = status
        self.task_type = task_type
        self.intent = intent
        self.confidence = confidence
        self.routing_method = routing_method
        self.threat_level = threat_level
        self.requires_approval = requires_approval
        self.parameters = parameters or {}
        self.block_reason = block_reason
        self.plan = plan
        self.output = output

    def to_dict(self) -> dict:
        return {
            "id": self.action_id,
            "status": self.status,
            "task_type": self.task_type,
            "intent": self.intent,
            "confidence": self.confidence,
            "routing_method": self.routing_method,
            "threat_level": self.threat_level,
            "requires_approval": self.requires_approval,
            "parameters": self.parameters,
            "block_reason": self.block_reason,
            "output": self.output,
        }

    # Backward compat: expose decision-like interface
    @property
    def decision(self):
        class _D:
            def __init__(self, parent):
                self.task_type = type("T", (), {"value": parent.task_type})()
                self.extracted_intent = parent.intent
                self.confidence = parent.confidence
                self.routing_method = type("R", (), {"value": parent.routing_method})()
                self.parameters = parent.parameters
        return _D(self)


# ──────────────────────────────────────────────────────────────────────────────
# Event Emitter (wraps WebSocket manager)
# ──────────────────────────────────────────────────────────────────────────────

async def _emit(session_id: str, event):
    """Emit a typed event to the WebSocket manager."""
    try:
        await manager.send_to_session(session_id, event.to_ws_payload())
    except Exception as e:
        logger.debug(f"Event emit failed: {e}")


# ──────────────────────────────────────────────────────────────────────────────
# ExecutionOrchestrator
# ──────────────────────────────────────────────────────────────────────────────

class ExecutionOrchestrator:
    """Routes → Guards → executes browser tasks, emitting typed events throughout."""

    async def process(
        self,
        user_input: str,
        session_id: str,
        db: AsyncSession,
        target_engine: Optional[str] = None,
        execution_mode: str = ExecutionMode.AUTONOMOUS,
        user_id: str = "",
    ) -> OrchestratorResult:
        """Process user input through the full pipeline."""
        action_id = str(uuid.uuid4())
        logger.info(f"Orchestrator: processing action={action_id[:8]} session={session_id}")

        # Step 1: Route (web | query). Ambiguous requests use the LLM classifier.
        decision = task_router.classify(user_input, target_engine=target_engine)
        if decision.task_type == TaskType.AMBIGUOUS and target_engine != "web":
            decision = await task_router.classify_with_llm(user_input)
        logger.info(f"Router: type={decision.task_type.value} confidence={decision.confidence:.2f}")

        # Step 2: Log action
        await self._log_action(
            db=db, action_id=action_id, session_id=session_id,
            action_type=decision.task_type.value,
            description=decision.extracted_intent,
            command=user_input, status="pending",
            threat_level="none", requires_approval=False,
        )

        # Step 3: Pure queries — answered by the LLM stream, no browser needed
        if decision.task_type == TaskType.QUERY:
            await self._update_action(db, action_id, "completed")
            return OrchestratorResult(
                action_id=action_id, status="dispatched",
                task_type="query", intent=decision.extracted_intent,
                confidence=decision.confidence,
                routing_method=decision.routing_method.value,
            )

        # Step 4: Everything else is browser work.
        return await self._execute_web_task(
            user_input=user_input,
            decision=decision,
            action_id=action_id,
            session_id=session_id,
            db=db,
            execution_mode=execution_mode,
            user_id=user_id,
        )

    async def _execute_web_task(
        self,
        user_input: str,
        decision,
        action_id: str,
        session_id: str,
        db: AsyncSession,
        execution_mode: str = ExecutionMode.AUTONOMOUS,
        user_id: str = "",
    ) -> OrchestratorResult:
        """Run one browser task under the task lifecycle + Human-in-the-Loop manager.

        The task (not the browser) moves through the TaskState machine. Whatever
        the outcome — completed, failed, cancelled or terminated after a 120 s
        intervention timeout — the browser session is left open.
        """
        import time as _time
        from app.services.hitl_manager import (
            hitl_manager, task_lifecycle, InterventionKind, TaskTerminated,
        )
        from app.services.task_lifecycle import TaskState

        t0 = _time.perf_counter()
        url = decision.parameters.get("url") or ""
        task_lifecycle.create(session_id, user_id, user_input, task_id=action_id)
        current = asyncio.current_task()
        if current is not None:
            task_lifecycle.attach_runner(action_id, current)
        await task_lifecycle.transition(action_id, TaskState.RUNNING, "task accepted")
        task_lifecycle.save_checkpoint(action_id, phase="security_check", url=url)

        def _result(status: str, output: str, threat: str = "none", block_reason: str = "") -> OrchestratorResult:
            return OrchestratorResult(
                action_id=action_id, status=status, task_type="web",
                intent=decision.extracted_intent, confidence=decision.confidence,
                routing_method=decision.routing_method.value, threat_level=threat,
                block_reason=block_reason, parameters=decision.parameters, output=output,
            )

        try:
            # 1. Security inspection via MalwareGuard (deterministic, no LLM)
            check_cmd = OpenURL(
                url=url or "about:blank",
                description=user_input,
                requires_approval=bool(decision.requires_approval),
            )
            ctx = GuardContext(
                action_id=action_id, task_id=action_id, session_id=session_id,
                execution_mode=execution_mode, raw_input=user_input,
                event_emitter=lambda evt: _emit(session_id, evt),
            )
            guard_result: PipelineResult = await malware_guard.validate(check_cmd, ctx)
            if not guard_result.allowed:
                reason = guard_result.block_reason or "Blocked by Malware Guard"
                await task_lifecycle.transition(action_id, TaskState.FAILED, reason)
                await _emit(session_id, TaskFailedEvent(
                    type=EventType.TASK_FAILED, session_id=session_id, task_id=action_id,
                    failed_at_step=0, reason=reason,
                ))
                await self._update_action(db, action_id, "failed",
                                          threat_level=guard_result.highest_risk.value, error_message=reason)
                return _result("blocked", f"Action blocked by Malware Guard: {reason}",
                               guard_result.highest_risk.value, reason)

            # 2. Consequential request → explicit user confirmation (same 120 s rule)
            if guard_result.requires_approval:
                await self._update_action(db, action_id, "awaiting_approval", requires_approval=True)
                answer = await hitl_manager.request(
                    action_id,
                    InterventionKind.CONFIRMATION,
                    "Confirmation required",
                    (
                        f"Your request \"{user_input[:200]}\" may have consequences that cannot be undone. "
                        "I paused before doing anything. Reply Approve to continue or Deny to stop this task."
                    ),
                    speak_text="I need your confirmation before I continue. Please approve or deny this task.",
                    options=["Approve", "Deny"],
                    allow_free_text=False,
                )
                if answer.option != "Approve":
                    await task_lifecycle.stop(action_id, TaskState.CANCELLED, "Declined by user")
                    await self._update_action(db, action_id, "cancelled", error_message="Declined by user")
                    return _result("cancelled", "Task cancelled — you declined the confirmation.")
                task_lifecycle.save_checkpoint(action_id, phase="confirmed")

            # 3. Execute in the browser
            await _emit(session_id, TaskStartedEvent(
                type=EventType.TASK_STARTED, session_id=session_id, task_id=action_id,
                original_intent=user_input, total_steps=20,
                highest_risk=guard_result.highest_risk.value, requires_any_approval=guard_result.requires_approval,
            ))
            await self._update_action(db, action_id, "running")
            page = await self._acquire_browser_page(action_id, session_id, user_id)
            task_lifecycle.save_checkpoint(action_id, phase="browser_execution")
            from app.services.web_engine import web_engine
            try:
                web_result = await web_engine.run_task(
                    task_query=user_input, url=url, session_id=session_id, task_id=action_id, page=page,
                )
            except TaskTerminated:
                raise
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.error(f"Web engine execution error: {e}", exc_info=True)
                web_result = {"success": False, "error": str(e), "steps": 0}

            elapsed = (_time.perf_counter() - t0) * 1000
            steps = web_result.get("steps", 1)
            output = web_result.get("output", "")
            if web_result.get("success", False):
                await task_lifecycle.transition(action_id, TaskState.COMPLETED, "task completed")
                await _emit(session_id, TaskCompletedEvent(
                    type=EventType.TASK_COMPLETED, session_id=session_id, task_id=action_id,
                    steps_completed=steps, steps_failed=0, total_duration_ms=elapsed,
                ))
                await self._update_action(db, action_id, "completed",
                                          result={"output": output, "steps": steps, "duration_ms": elapsed})
                return _result("completed", output or f"Successfully executed web task across {steps} step(s).")

            fail_reason = web_result.get("error", "") or "Web task could not be completed"
            await task_lifecycle.transition(action_id, TaskState.FAILED, fail_reason)
            await _emit(session_id, TaskFailedEvent(
                type=EventType.TASK_FAILED, session_id=session_id, task_id=action_id,
                failed_at_step=steps, reason=fail_reason,
            ))
            await self._update_action(db, action_id, "failed", error_message=fail_reason,
                                      result={"error": fail_reason, "steps": steps, "duration_ms": elapsed})
            return _result("failed", fail_reason)

        except TaskTerminated as stop:
            final = "cancelled" if stop.state == TaskState.CANCELLED else "terminated"
            await self._update_action(db, action_id, "cancelled", error_message=stop.user_message)
            return _result(final, stop.user_message)
        except asyncio.CancelledError:
            # Runner cancelled (user cancel / shutdown). Record it, then propagate.
            record = task_lifecycle.get(action_id)
            if record is not None and not record.is_terminal:
                await task_lifecycle.transition(action_id, TaskState.CANCELLED, "Task runner cancelled")
            await self._update_action(db, action_id, "cancelled", error_message="Task cancelled")
            raise
        except Exception as e:
            record = task_lifecycle.get(action_id)
            if record is not None and not record.is_terminal:
                await task_lifecycle.transition(action_id, TaskState.FAILED, f"Internal error: {e}")
            await self._update_action(db, action_id, "failed", error_message=str(e)[:500])
            raise

    async def _acquire_browser_page(self, task_id: str, session_id: str, user_id: str):
        """Get the agent tab of the persistent Chrome session.

        Profile/browser problems are never guessed around: the user is asked
        (Retry / Cancel) through the shared HITL manager with the 120 s rule.
        """
        from app.services.browser_session import BrowserErrorCode, BrowserSessionError, browser_sessions
        from app.services.hitl_manager import InterventionKind, TaskTerminated, hitl_manager, task_lifecycle
        from app.services.task_lifecycle import TaskState

        profile_codes = {
            BrowserErrorCode.NO_PROFILE_SELECTED, BrowserErrorCode.PROFILE_NOT_AUTHORIZED,
            BrowserErrorCode.PROFILE_NOT_FOUND, BrowserErrorCode.PROFILE_IN_USE,
        }
        while True:
            try:
                page = await browser_sessions.page_for_session(session_id, user_id)
                task_lifecycle.save_checkpoint(task_id, browser_tab_url=page.url)
                return page
            except BrowserSessionError as exc:
                kind = (InterventionKind.PROFILE_UNAVAILABLE if exc.code in profile_codes
                        else InterventionKind.BROWSER_UNAVAILABLE)
                answer = await hitl_manager.request(
                    task_id, kind, "Browser access needed",
                    f"I could not open your Chrome session for this task. {exc.user_message} "
                    "Reply Retry when it is ready, or Cancel to stop this task.",
                    speak_text="I am having a problem accessing your Chrome profile. "
                               "Please check the browser and reply retry or cancel.",
                    options=["Retry", "Cancel"],
                    allow_free_text=False,
                )
                if answer.option != "Retry":
                    await task_lifecycle.stop(task_id, TaskState.CANCELLED, "Cancelled by user")
                    raise TaskTerminated(task_id, TaskState.CANCELLED, "Task cancelled.")

    async def _log_action(self, db, action_id, session_id, action_type, description,
                          command, status, threat_level, requires_approval, error_message=""):
        from app.models.models import ActionLog, ActionStatus, ThreatLevel as TL
        try:
            status_map = {
                "pending": ActionStatus.PENDING, "awaiting_approval": ActionStatus.AWAITING_APPROVAL,
                "completed": ActionStatus.COMPLETED, "failed": ActionStatus.FAILED,
                "cancelled": ActionStatus.CANCELLED, "dispatched": ActionStatus.RUNNING,
            }
            threat_map = {
                "none": TL.NONE, "low": TL.LOW, "medium": TL.MEDIUM,
                "high": TL.HIGH, "critical": TL.CRITICAL,
            }
            log = ActionLog(
                id=action_id, session_id=session_id, action_type=action_type,
                description=description, command=command[:1000],
                status=status_map.get(status, ActionStatus.PENDING),
                threat_level=threat_map.get(threat_level, TL.NONE),
                requires_approval=requires_approval, error_message=error_message,
                created_at=datetime.utcnow(),
            )
            db.add(log)
            await db.flush()
        except Exception as e:
            logger.error(f"Failed to log action: {e}")

    async def _update_action(
        self,
        db,
        action_id,
        status,
        requires_approval=None,
        threat_level=None,
        result=None,
        error_message=None,
    ):
        from app.models.models import ActionLog, ActionStatus, ThreatLevel as TL
        from sqlalchemy import select, update
        try:
            status_map = {
                "pending": ActionStatus.PENDING, "running": ActionStatus.RUNNING,
                "completed": ActionStatus.COMPLETED, "failed": ActionStatus.FAILED,
                "awaiting_approval": ActionStatus.AWAITING_APPROVAL, "cancelled": ActionStatus.CANCELLED,
            }
            update_vals = {
                "status": status_map.get(status, ActionStatus.COMPLETED),
            }
            if status not in {"pending", "running", "awaiting_approval"}:
                update_vals["completed_at"] = datetime.utcnow()
            if requires_approval is not None:
                update_vals["requires_approval"] = requires_approval
            if threat_level:
                threat_map = {"none": TL.NONE, "low": TL.LOW, "medium": TL.MEDIUM,
                              "high": TL.HIGH, "critical": TL.CRITICAL}
                update_vals["threat_level"] = threat_map.get(threat_level, TL.NONE)
            if result is not None:
                update_vals["result"] = result
            if error_message is not None:
                update_vals["error_message"] = error_message
            await db.execute(
                update(ActionLog).where(ActionLog.id == action_id).values(**update_vals)
            )
            await db.commit()
        except Exception as e:
            logger.error(f"Failed to update action: {e}")


# Singleton
orchestrator = ExecutionOrchestrator()
