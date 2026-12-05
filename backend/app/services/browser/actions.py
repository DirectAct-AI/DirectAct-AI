"""
Dynamic Browser Action Executor
===============================
Typed, reusable browser primitives. The AI planner must emit exactly one of
these per step; anything else fails Pydantic validation and is treated as an
invalid model output (→ retry, then Human-in-the-Loop).

Elements are addressed by inspector refs (``e12``), never by guessed selectors.
"""
from __future__ import annotations

import asyncio
import re
from enum import Enum
from typing import Annotated, Any, Literal, Optional, Union

from pydantic import BaseModel, Field, TypeAdapter, field_validator

from app.services.browser.inspector import REF_ATTR
from app.services.security_guard import security_guard

_REF_PATTERN = r"^e\d{1,4}$"
ALLOWED_KEYS = frozenset({"Enter", "Tab", "Escape", "ArrowDown", "ArrowUp", "PageDown", "PageUp", "Space"})


class _Base(BaseModel):
    reason: str = Field(default="", max_length=400)
    model_config = {"extra": "ignore"}


class NavigateAction(_Base):
    action: Literal["navigate"]
    url: str = Field(min_length=1, max_length=2000)

    @field_validator("url")
    @classmethod
    def _scheme(cls, v: str) -> str:
        v = v.strip()
        # Keep any explicit scheme (javascript:, file:, data:, chrome:, http:…) so the
        # guard's scheme policy judges it; only bare hosts ("example.com",
        # "localhost:8080") get https:// prepended.
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:(?!\d)", v):
            return v
        return "https://" + v


class ClickAction(_Base):
    action: Literal["click"]
    ref: str = Field(pattern=_REF_PATTERN)


class TypeAction(_Base):
    action: Literal["type"]
    ref: str = Field(pattern=_REF_PATTERN)
    text: str = Field(max_length=2000)
    submit: bool = False            # press Enter afterwards


class SelectAction(_Base):
    action: Literal["select"]
    ref: str = Field(pattern=_REF_PATTERN)
    option: str = Field(min_length=1, max_length=200)


class CheckAction(_Base):
    action: Literal["check"]
    ref: str = Field(pattern=_REF_PATTERN)
    checked: bool = True


class PressAction(_Base):
    action: Literal["press"]
    key: str

    @field_validator("key")
    @classmethod
    def _key(cls, v: str) -> str:
        if v not in ALLOWED_KEYS:
            raise ValueError(f"key must be one of {sorted(ALLOWED_KEYS)}")
        return v


class ScrollAction(_Base):
    action: Literal["scroll"]
    direction: Literal["up", "down", "top", "bottom"] = "down"


class ReadAction(_Base):
    action: Literal["read"]
    ref: Optional[str] = Field(default=None, pattern=_REF_PATTERN)


class NewTabAction(_Base):
    action: Literal["new_tab"]
    url: Optional[str] = None


class SwitchTabAction(_Base):
    action: Literal["switch_tab"]
    index: int = Field(ge=0, le=50)


class GoBackAction(_Base):
    action: Literal["go_back"]


class WaitAction(_Base):
    action: Literal["wait"]
    seconds: float = Field(default=1.0, ge=0.1, le=10)
    for_text: Optional[str] = Field(default=None, max_length=200)


class AskUserAction(_Base):
    action: Literal["ask_user"]
    question: str = Field(min_length=3, max_length=600)


class DoneAction(_Base):
    action: Literal["done"]
    summary: str = Field(min_length=1, max_length=2000)


class FailAction(_Base):
    action: Literal["fail"]
    summary: str = Field(min_length=1, max_length=1000)


BrowserAction = Annotated[
    Union[NavigateAction, ClickAction, TypeAction, SelectAction, CheckAction, PressAction, ScrollAction,
          ReadAction, NewTabAction, SwitchTabAction, GoBackAction, WaitAction, AskUserAction, DoneAction, FailAction],
    Field(discriminator="action"),
]
_ADAPTER = TypeAdapter(BrowserAction)

ACTION_SCHEMA_HELP = """Respond with ONE JSON object, one of:
{"action":"navigate","url":"https://…","reason":"…"}
{"action":"click","ref":"e12","reason":"…"}
{"action":"type","ref":"e7","text":"…","submit":false,"reason":"…"}
{"action":"select","ref":"e9","option":"<visible option text>","reason":"…"}
{"action":"check","ref":"e4","checked":true,"reason":"…"}
{"action":"press","key":"Enter|Tab|Escape|ArrowDown|ArrowUp|PageDown|PageUp|Space","reason":"…"}
{"action":"scroll","direction":"down|up|top|bottom","reason":"…"}
{"action":"read","ref":"e3"(optional),"reason":"…"}
{"action":"new_tab","url":"https://…"(optional)} | {"action":"switch_tab","index":0} | {"action":"go_back"}
{"action":"wait","seconds":2,"for_text":"optional text to wait for"}
{"action":"ask_user","question":"what you need from the user"}
{"action":"done","summary":"what was accomplished, with evidence from the page"}
{"action":"fail","summary":"why the task cannot be completed"}"""


def parse_action(data: Any) -> BrowserAction:
    """Validate raw LLM output into a typed action (raises pydantic.ValidationError)."""
    return _ADAPTER.validate_python(data)


class ActionErrorKind(str, Enum):
    ELEMENT_NOT_FOUND = "element_not_found"
    ELEMENT_DISABLED = "element_disabled"
    NAVIGATION_FAILED = "navigation_failed"
    BLOCKED_BY_POLICY = "blocked_by_policy"
    TIMEOUT = "timeout"
    INVALID_TARGET = "invalid_target"
    BROWSER_ERROR = "browser_error"


class ActionError(RuntimeError):
    def __init__(self, kind: ActionErrorKind, message: str) -> None:
        super().__init__(message)
        self.kind = kind


class ActionResult(BaseModel):
    ok: bool = True
    detail: str = ""
    page: Any = None            # page to continue on (tabs may change)
    text: Optional[str] = None  # read output

    model_config = {"arbitrary_types_allowed": True}


class BrowserActionExecutor:
    """Executes typed actions on a Playwright page. Never closes pages or the browser."""

    def __init__(self, timeout_ms: int = 15000) -> None:
        self.timeout_ms = timeout_ms

    def _locator(self, page: Any, ref: str):
        return page.locator(f'[{REF_ATTR}="{ref}"]').first

    async def _require(self, page: Any, ref: str):
        loc = self._locator(page, ref)
        if await loc.count() == 0:
            raise ActionError(ActionErrorKind.ELEMENT_NOT_FOUND, f"Element {ref} is no longer on the page")
        return loc

    async def execute(self, action: Any, page: Any, tabs: Optional[list[Any]] = None) -> ActionResult:
        try:
            return await self._execute(action, page, tabs or [])
        except ActionError:
            raise
        except asyncio.TimeoutError as exc:
            raise ActionError(ActionErrorKind.TIMEOUT, f"{action.action} timed out") from exc
        except Exception as exc:  # Playwright errors → typed errors for recovery
            msg = str(exc).splitlines()[0][:300]
            low = msg.lower()
            if "timeout" in low:
                kind = ActionErrorKind.TIMEOUT
            elif "disabled" in low or "not enabled" in low:
                kind = ActionErrorKind.ELEMENT_DISABLED
            elif "net::" in low or "navigation" in low:
                kind = ActionErrorKind.NAVIGATION_FAILED
            else:
                kind = ActionErrorKind.BROWSER_ERROR
            raise ActionError(kind, msg) from exc

    async def _execute(self, action: Any, page: Any, tabs: list[Any]) -> ActionResult:
        t = self.timeout_ms
        kind = action.action
        if kind == "navigate":
            verdict = security_guard.scan_url(action.url)
            if not verdict.allowed:
                raise ActionError(ActionErrorKind.BLOCKED_BY_POLICY, verdict.reason)
            resp = await page.goto(action.url, wait_until="domcontentloaded", timeout=30000)
            status = resp.status if resp is not None else 0
            if status >= 400:
                raise ActionError(ActionErrorKind.NAVIGATION_FAILED, f"{action.url} answered HTTP {status}")
            return ActionResult(detail=f"Opened {page.url}", page=page)
        if kind == "click":
            loc = await self._require(page, action.ref)
            await loc.scroll_into_view_if_needed(timeout=t)
            await loc.click(timeout=t)
            return ActionResult(detail=f"Clicked {action.ref}", page=page)
        if kind == "type":
            loc = await self._require(page, action.ref)
            await loc.fill(action.text, timeout=t)
            if action.submit:
                await loc.press("Enter", timeout=t)
            return ActionResult(detail=f"Typed into {action.ref}", page=page)
        if kind == "select":
            loc = await self._require(page, action.ref)
            try:
                await loc.select_option(label=action.option, timeout=t)
            except Exception:
                await loc.select_option(value=action.option, timeout=t)
            return ActionResult(detail=f"Selected '{action.option}' in {action.ref}", page=page)
        if kind == "check":
            loc = await self._require(page, action.ref)
            await loc.set_checked(action.checked, timeout=t)
            return ActionResult(detail=f"{'Checked' if action.checked else 'Unchecked'} {action.ref}", page=page)
        if kind == "press":
            await page.keyboard.press(action.key)
            return ActionResult(detail=f"Pressed {action.key}", page=page)
        if kind == "scroll":
            script = {"down": "window.scrollBy(0, innerHeight*0.8)", "up": "window.scrollBy(0, -innerHeight*0.8)",
                      "top": "window.scrollTo(0, 0)", "bottom": "window.scrollTo(0, document.body.scrollHeight)"}
            await page.evaluate(script[action.direction])
            return ActionResult(detail=f"Scrolled {action.direction}", page=page)
        if kind == "read":
            if action.ref:
                loc = await self._require(page, action.ref)
                txt = await loc.inner_text(timeout=t)
            else:
                txt = await page.evaluate("document.body ? document.body.innerText : ''")
            txt = " ".join((txt or "").split())[:3000]
            return ActionResult(detail=f"Read {len(txt)} characters", page=page, text=txt)
        if kind == "new_tab":
            new_page = await page.context.new_page()
            if action.url:
                verdict = security_guard.scan_url(action.url)
                if not verdict.allowed:
                    raise ActionError(ActionErrorKind.BLOCKED_BY_POLICY, verdict.reason)
                await new_page.goto(action.url, wait_until="domcontentloaded", timeout=30000)
            return ActionResult(detail="Opened a new tab", page=new_page)
        if kind == "switch_tab":
            if not 0 <= action.index < len(tabs):
                raise ActionError(ActionErrorKind.INVALID_TARGET, f"There is no tab #{action.index}")
            target = tabs[action.index]
            await target.bring_to_front()
            return ActionResult(detail=f"Switched to tab #{action.index}", page=target)
        if kind == "go_back":
            await page.go_back(wait_until="domcontentloaded", timeout=30000)
            return ActionResult(detail="Went back", page=page)
        if kind == "wait":
            if action.for_text:
                await page.get_by_text(action.for_text).first.wait_for(timeout=int(action.seconds * 1000))
            else:
                await asyncio.sleep(action.seconds)
            return ActionResult(detail="Waited", page=page)
        raise ActionError(ActionErrorKind.INVALID_TARGET, f"'{kind}' is not an executable action")
