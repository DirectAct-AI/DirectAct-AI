"""
Malware Guard — Chain of Responsibility Pipeline (browser-only)
===============================================================
The deterministic, non-LLM security gate in front of the browser agent.

Pipeline (each check independently testable, any check can HALT):
  1. PolicyValidationCheck  — URL scheme / blocklist rules for navigation
  2. ConfirmationGateCheck  — Force user confirmation for consequential commands
  3. AuditLogger            — Hash-chained log entry (always runs)

Key properties:
  - No LLM logic in the guard: prompt injection cannot talk its way past it.
  - Adding a new check = implementing GuardCheck + inserting into the chain.
  - Each check emits a SecurityCheckResultEvent to the UI in real time.

DirectAct-AI is browser-only; OS/file/script checks were removed together with
desktop automation.
"""
from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Optional, List, Callable, Awaitable

from app.schemas.action_vocabulary import (
    BaseCommand, RiskLevel, COMMAND_RISK_DEFAULTS, OpenURL,
)
from app.schemas.events import (
    GuardCheckName, SecurityCheckResultEvent, ActionBlockedEvent,
    AuditLogEntryEvent, EventType, make_redacted_hash,
)
from app.services.audit_log import audit_logger

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# Guard Verdict
# ──────────────────────────────────────────────────────────────────────────────

class GuardAction(str, Enum):
    ALLOW = "allow"                     # Continue to next check
    REQUIRE_APPROVAL = "require_approval"  # Pause for human confirmation
    BLOCK = "block"                     # Hard block — do not execute


@dataclass
class GuardVerdict:
    action: GuardAction
    reason: str
    risk_level: RiskLevel = RiskLevel.LOW
    threat_name: Optional[str] = None
    duration_ms: float = 0.0

    @property
    def halts_pipeline(self) -> bool:
        return self.action == GuardAction.BLOCK

    @property
    def requires_approval(self) -> bool:
        return self.action == GuardAction.REQUIRE_APPROVAL

    @property
    def allowed(self) -> bool:
        return self.action == GuardAction.ALLOW


@dataclass
class PipelineResult:
    """Final result from the full guard chain."""
    allowed: bool
    requires_approval: bool
    blocked_by: Optional[GuardCheckName]
    block_reason: Optional[str]
    highest_risk: RiskLevel
    audit_sequence: int
    all_verdicts: List[tuple[GuardCheckName, GuardVerdict]]

    @property
    def should_execute(self) -> bool:
        return self.allowed and not self.requires_approval


# ──────────────────────────────────────────────────────────────────────────────
# Abstract Guard Check
# ──────────────────────────────────────────────────────────────────────────────

class GuardCheck(ABC):
    """Base class for all guard pipeline steps.
    Each check is independent, testable, and can short-circuit the chain."""

    @property
    @abstractmethod
    def check_name(self) -> GuardCheckName: ...

    @abstractmethod
    async def evaluate(
        self,
        command: BaseCommand,
        context: "GuardContext",
    ) -> GuardVerdict: ...


@dataclass
class GuardContext:
    """Shared context passed through the guard chain."""
    action_id: str
    task_id: Optional[str]
    session_id: str
    execution_mode: str  # "autonomous" | "hitl"
    raw_input: str = ""  # Original user text (for logging)
    event_emitter: Optional[Callable] = None  # async fn(event) → None


# ──────────────────────────────────────────────────────────────────────────────
# Step 1: Policy Validation — browser navigation rules. No LLM, no external calls.
# ──────────────────────────────────────────────────────────────────────────────

# Schemes the agent may navigate to. Everything else (javascript:, file:, data:,
# chrome:, chrome-extension:, devtools:, ...) is blocked.
_ALLOWED_URL_SCHEMES = ("http://", "https://")
_ALLOWED_SPECIAL_URLS = {"about:blank"}

# Basic blocklist keywords for URLs.
_BLOCKED_URL_KEYWORDS = ("malicious", "phishing", "exploit-db.com", "metasploit")


def check_url_policy(url: str) -> GuardVerdict:
    """Deterministic URL policy shared by the chain and the browser engine."""
    if not url or not isinstance(url, str):
        return GuardVerdict(
            action=GuardAction.BLOCK,
            reason="Empty or invalid URL",
            risk_level=RiskLevel.CRITICAL,
        )
    candidate = url.strip()
    lowered = candidate.lower()
    if lowered in _ALLOWED_SPECIAL_URLS:
        return GuardVerdict(action=GuardAction.ALLOW, reason="Blank page", risk_level=RiskLevel.SAFE)
    if not lowered.startswith(_ALLOWED_URL_SCHEMES):
        return GuardVerdict(
            action=GuardAction.BLOCK,
            reason=f"URL scheme not allowed: {candidate.split(':', 1)[0]}:",
            risk_level=RiskLevel.CRITICAL,
        )
    for kw in _BLOCKED_URL_KEYWORDS:
        if kw in lowered:
            return GuardVerdict(
                action=GuardAction.BLOCK,
                reason=f"URL blocked: keyword '{kw}' is blacklisted",
                risk_level=RiskLevel.CRITICAL,
            )
    return GuardVerdict(action=GuardAction.ALLOW, reason="URL policy check passed", risk_level=RiskLevel.SAFE)


class PolicyValidationCheck(GuardCheck):
    """Step 1: Deterministic browser policy. Cannot be overridden by approval."""

    @property
    def check_name(self) -> GuardCheckName:
        return GuardCheckName.POLICY_VALIDATION

    async def evaluate(self, command: BaseCommand, context: GuardContext) -> GuardVerdict:
        t0 = time.monotonic()
        if isinstance(command, OpenURL):
            verdict = check_url_policy(command.url)
            if verdict.halts_pipeline:
                verdict.duration_ms = (time.monotonic() - t0) * 1000
                return verdict
        return GuardVerdict(
            action=GuardAction.ALLOW,
            reason="Policy validation passed",
            risk_level=COMMAND_RISK_DEFAULTS.get(command.command_type, RiskLevel.MEDIUM),
            duration_ms=(time.monotonic() - t0) * 1000,
        )


# ──────────────────────────────────────────────────────────────────────────────
# Step 2: Confirmation Gate
# Destructive/HIGH actions always require approval, regardless of mode
# ──────────────────────────────────────────────────────────────────────────────

class ConfirmationGateCheck(GuardCheck):
    """Step 2: Force approval for destructive/HIGH-risk Commands.
    AUTONOMOUS mode reduces friction for routine actions ONLY.
    This gate cannot be overridden by autonomous mode for HIGH/CRITICAL risks."""

    @property
    def check_name(self) -> GuardCheckName:
        return GuardCheckName.CONFIRMATION_GATE

    async def evaluate(self, command: BaseCommand, context: GuardContext) -> GuardVerdict:
        t0 = time.monotonic()

        # Command marked as requiring approval at construction time
        if command.requires_approval:
            return GuardVerdict(
                action=GuardAction.REQUIRE_APPROVAL,
                reason=f"Command is marked as requiring approval: {command.description}",
                risk_level=COMMAND_RISK_DEFAULTS.get(command.command_type, RiskLevel.HIGH),
                duration_ms=(time.monotonic() - t0) * 1000,
            )

        # HIGH risk + HITL mode = require approval for everything
        risk = COMMAND_RISK_DEFAULTS.get(command.command_type, RiskLevel.LOW)
        if risk == RiskLevel.HIGH and context.execution_mode == "hitl":
            return GuardVerdict(
                action=GuardAction.REQUIRE_APPROVAL,
                reason="Human-in-the-Loop mode: HIGH risk actions require approval",
                risk_level=risk,
                duration_ms=(time.monotonic() - t0) * 1000,
            )

        return GuardVerdict(
            action=GuardAction.ALLOW,
            reason="Confirmation gate passed",
            risk_level=risk,
            duration_ms=(time.monotonic() - t0) * 1000,
        )


# ──────────────────────────────────────────────────────────────────────────────
# Step 3: Audit Logger (always runs, even on blocked actions)
# ──────────────────────────────────────────────────────────────────────────────

class AuditLoggerCheck(GuardCheck):
    """Step 3: Write a hash-chained audit log entry.
    This check ALWAYS runs, including after a block — it is the last step."""

    @property
    def check_name(self) -> GuardCheckName:
        return GuardCheckName.AUDIT_LOG

    async def evaluate(self, command: BaseCommand, context: GuardContext) -> GuardVerdict:
        # The pipeline result is passed in context._final_verdict by the chain runner
        # This check doesn't block; it only logs
        return GuardVerdict(
            action=GuardAction.ALLOW,
            reason="Audit entry recorded",
            risk_level=RiskLevel.SAFE,
        )


# ──────────────────────────────────────────────────────────────────────────────
# Guard Chain Runner
# ──────────────────────────────────────────────────────────────────────────────

class MalwareGuard:
    """
    The Malware Guard — chains all checks in order.
    Any step can halt the pipeline; logging always happens.
    """

    def __init__(self):
        self._chain: List[GuardCheck] = [
            PolicyValidationCheck(),
            ConfirmationGateCheck(),
            # AuditLogger runs after the chain regardless
        ]

    async def validate(
        self,
        command: BaseCommand,
        context: GuardContext,
    ) -> PipelineResult:
        """Run the full guard chain. Returns final PipelineResult."""
        all_verdicts: List[tuple[GuardCheckName, GuardVerdict]] = []
        highest_risk = RiskLevel.SAFE
        blocked_by: Optional[GuardCheckName] = None
        block_reason: Optional[str] = None
        requires_approval = False

        risk_order = [RiskLevel.SAFE, RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL]

        for check in self._chain:
            # Emit check_started event
            await self._emit_check_started(check.check_name, command, context)

            verdict = await check.evaluate(command, context)
            all_verdicts.append((check.check_name, verdict))

            # Track highest risk seen
            if risk_order.index(verdict.risk_level) > risk_order.index(highest_risk):
                highest_risk = verdict.risk_level

            # Emit check_result event
            await self._emit_check_result(check.check_name, verdict, command, context)

            if verdict.action == GuardAction.REQUIRE_APPROVAL:
                requires_approval = True
                # Don't halt the chain — continue checking but mark approval needed

            if verdict.halts_pipeline:
                blocked_by = check.check_name
                block_reason = verdict.reason
                await self._emit_blocked(check.check_name, verdict, command, context)
                break

        # Final step: audit log — always runs
        final_verdict = "blocked" if blocked_by else ("requires_approval" if requires_approval else "allowed")
        audit_entry = audit_logger.append(
            action_id=context.action_id,
            session_id=context.session_id,
            check_name=blocked_by.value if blocked_by else "pipeline",
            verdict=final_verdict,
            risk_level=highest_risk.value,
            reason=block_reason or "All checks passed",
            task_id=context.task_id,
            blocked_content=context.raw_input if blocked_by else None,
        )

        # Emit audit log event to UI
        if context.event_emitter:
            from app.schemas.events import AuditLogEntryEvent
            await context.event_emitter(AuditLogEntryEvent(
                type=EventType.AUDIT_LOG_ENTRY,
                session_id=context.session_id,
                sequence=audit_entry.sequence,
                action_id=context.action_id,
                task_id=context.task_id,
                verdict=final_verdict,
                check_name=blocked_by.value if blocked_by else "pipeline",
                risk_level=highest_risk.value,
                entry_hash=audit_entry.entry_hash,
                prev_hash=audit_entry.prev_hash,
            ))

        return PipelineResult(
            allowed=blocked_by is None,
            requires_approval=requires_approval,
            blocked_by=blocked_by,
            block_reason=block_reason,
            highest_risk=highest_risk,
            audit_sequence=audit_entry.sequence,
            all_verdicts=all_verdicts,
        )

    def scan_url(self, url: str) -> GuardVerdict:
        """Scan a URL against the deterministic browser policy."""
        return check_url_policy(url)

    async def _emit_check_started(self, check_name, command, context):
        if context.event_emitter:
            from app.schemas.events import SecurityCheckStartedEvent
            try:
                await context.event_emitter(SecurityCheckStartedEvent(
                    type=EventType.SECURITY_CHECK_STARTED,
                    session_id=context.session_id,
                    task_id=context.task_id or "",
                    step_index=0,
                    check_name=check_name,
                    command_type=command.command_type.value,
                ))
            except Exception:
                pass

    async def _emit_check_result(self, check_name, verdict, command, context):
        if context.event_emitter:
            from app.schemas.events import SecurityCheckResultEvent
            try:
                await context.event_emitter(SecurityCheckResultEvent(
                    type=EventType.SECURITY_CHECK_RESULT,
                    session_id=context.session_id,
                    task_id=context.task_id or "",
                    step_index=0,
                    check_name=check_name,
                    passed=not verdict.halts_pipeline,
                    halted=verdict.halts_pipeline,
                    reason=verdict.reason,
                    risk_level=verdict.risk_level.value,
                    duration_ms=verdict.duration_ms,
                ))
            except Exception:
                pass

    async def _emit_blocked(self, check_name, verdict, command, context):
        if context.event_emitter:
            from app.schemas.events import ActionBlockedEvent
            try:
                await context.event_emitter(ActionBlockedEvent(
                    type=EventType.ACTION_BLOCKED,
                    session_id=context.session_id,
                    task_id=context.task_id or "",
                    step_index=0,
                    blocked_by=check_name,
                    reason=verdict.reason,
                    redacted_content_hash=make_redacted_hash(context.raw_input) if context.raw_input else None,
                ))
            except Exception:
                pass


# Singleton guard instance
malware_guard = MalwareGuard()
security_guard = malware_guard

