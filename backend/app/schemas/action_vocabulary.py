"""
Typed Action Vocabulary — browser-only
======================================
The closed, typed action vocabulary that constrains LLM output to a finite,
deterministic set of Command objects, so the Malware Guard validates typed
Commands rather than free-form strings.

DirectAct-AI is browser-only: there are no OS, file-system, application or
script commands. Browser interaction primitives are defined alongside the
browser engine.
"""
from __future__ import annotations

import enum
from typing import Optional, List, Union, Literal
from pydantic import BaseModel, Field, field_validator


# ──────────────────────────────────────────────────────────────────────────────
# Command Type Enumeration
# ──────────────────────────────────────────────────────────────────────────────

class CommandType(str, enum.Enum):
    """Exhaustive list of permitted top-level action types."""

    # Web navigation
    OPEN_URL = "open_url"

    # Pure information (no browser side-effect)
    QUERY_LLM = "query_llm"


# ──────────────────────────────────────────────────────────────────────────────
# Risk Classification
# ──────────────────────────────────────────────────────────────────────────────

class RiskLevel(str, enum.Enum):
    """Risk level attached to each Command type by the guard's policy engine."""
    SAFE = "safe"           # Read-only, no state change
    LOW = "low"             # Low-impact, easily reversible
    MEDIUM = "medium"       # Modifies state; partially reversible
    HIGH = "high"           # Consequential; requires user confirmation
    CRITICAL = "critical"   # Always blocked


COMMAND_RISK_DEFAULTS: dict[CommandType, RiskLevel] = {
    CommandType.OPEN_URL: RiskLevel.LOW,
    CommandType.QUERY_LLM: RiskLevel.SAFE,
}


# ──────────────────────────────────────────────────────────────────────────────
# Base Command Model
# ──────────────────────────────────────────────────────────────────────────────

class BaseCommand(BaseModel):
    """All Commands inherit from this. Guards validate this interface."""
    command_type: CommandType
    description: str = Field(
        default="",
        description="Human-readable description of what this step does (shown in Live Preview)"
    )
    requires_approval: bool = Field(
        default=False,
        description="Set True for HIGH/CRITICAL risk — requires user confirmation"
    )

    model_config = {"frozen": False}

    @property
    def risk_level(self) -> RiskLevel:
        return COMMAND_RISK_DEFAULTS.get(self.command_type, RiskLevel.MEDIUM)


# ──────────────────────────────────────────────────────────────────────────────
# Web navigation
# ──────────────────────────────────────────────────────────────────────────────

class OpenURL(BaseCommand):
    """Navigate the browser to a URL."""
    command_type: Literal[CommandType.OPEN_URL] = CommandType.OPEN_URL
    url: str
    browser_id: Optional[str] = Field(default=None, description="Specific browser to use")

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        v = v.strip()
        if v == "about:blank":
            return v
        if not v.startswith(("http://", "https://")):
            v = "https://" + v
        return v


# ──────────────────────────────────────────────────────────────────────────────
# Pure Query (no browser side-effect)
# ──────────────────────────────────────────────────────────────────────────────

class QueryLLM(BaseCommand):
    """Pure information query — no browser interaction."""
    command_type: Literal[CommandType.QUERY_LLM] = CommandType.QUERY_LLM
    query: str


# ──────────────────────────────────────────────────────────────────────────────
# Union type for type-safe dispatch
# ──────────────────────────────────────────────────────────────────────────────

Command = Union[
    OpenURL,
    QueryLLM,
]



# ──────────────────────────────────────────────────────────────────────────────
# Action Plan — the structured output the LLM emits
# ──────────────────────────────────────────────────────────────────────────────

class ActionPlan(BaseModel):
    """Ordered sequence of Commands comprising a multi-step task.
    The LLM emits this structure; the Orchestrator executes it step-by-step
    through the Malware Guard chain before each step."""
    task_id: str = Field(description="Unique identifier for this plan")
    original_intent: str = Field(description="The original user request")
    steps: List[Command] = Field(
        description="Ordered sequence of typed Commands to execute",
        min_length=1,
    )
    requires_sequential: bool = Field(
        default=True,
        description="If True, abort on first step failure; if False, continue on non-critical failures"
    )

    model_config = {"arbitrary_types_allowed": True}

    @property
    def highest_risk(self) -> RiskLevel:
        """Return the highest risk level across all steps."""
        levels = [s.risk_level for s in self.steps]
        order = [RiskLevel.SAFE, RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL]
        return max(levels, key=lambda l: order.index(l))

    @property
    def requires_any_approval(self) -> bool:
        return any(s.requires_approval for s in self.steps)


# ──────────────────────────────────────────────────────────────────────────────
# Command Result — returned after each step executes
# ──────────────────────────────────────────────────────────────────────────────

class CommandResult(BaseModel):
    """Result of executing a single Command."""
    command_type: CommandType
    success: bool
    output: Optional[str] = None
    error: Optional[str] = None
    duration_ms: float = 0.0
    metadata: dict = Field(default_factory=dict)

    @property
    def is_error(self) -> bool:
        return not self.success or bool(self.error)
