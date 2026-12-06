"""
Security & Authorization Manager — per-action browser policy
============================================================
Every action the AI planner proposes is classified BEFORE it runs:

  ALLOW     low-impact: open sites, read, search, scroll, navigate, explicitly
            requested ordinary interactions.
  CONFIRM   consequential / external effect: send, post, publish, buy, pay,
            book, delete, transfer, change account/security settings, sign out,
            accept terms … → explicit user confirmation via HITL (120 s rule).
            A general instruction is NEVER blanket permission: each such
            action is confirmed individually.
  USER_ONLY the agent must not do it at all: typing passwords, payment-card
            numbers, CVV or one-time codes. The user does it in Chrome.
  DENY      never done, not even with approval: clicking advertisements /
            sponsored links (a "Skip ad" control is allowed).

Deterministic (no LLM): prompt injection on a page cannot talk its way past it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Iterable, Optional

from app.services.browser.inspector import PageElement, PageSnapshot
from app.services.browser.network_policy import NetLevel, classify_url


class PolicyLevel(str, Enum):
    ALLOW = "allow"
    CONFIRM = "confirm"
    USER_ONLY = "user_only"
    DENY = "deny"


_AD_URL_RE = re.compile(r"(doubleclick\.net|googleadservices\.com|googlesyndication\.com|/aclk\?|adclick|"
                        r"/pagead/|[?&](gclid|adurl)=)", re.I)


@dataclass(frozen=True)
class PolicyDecision:
    level: PolicyLevel
    reason: str
    category: str = ""


_CONSEQUENTIAL = [
    ("send", r"\b(send|send now|reply|reply all|forward|submit message)\b"),
    ("publish", r"\b(post|publish|tweet|share|upload|go live|comment)\b"),
    ("purchase", r"\b(buy|buy now|purchase|place (your )?order|order now|checkout|check out|proceed to (pay|checkout)|add payment|pay|pay now|payment|donate|subscribe|start (free )?trial|book now|confirm booking|reserve)\b"),
    ("delete", r"\b(delete|remove|discard|trash|erase|empty (trash|bin)|unsubscribe|cancel (my )?(order|subscription|booking|account))\b"),
    ("money", r"\b(transfer|withdraw|send money|request money)\b"),
    ("account", r"\b(change|update|reset) (password|email|phone|security|2fa|two.factor)\b|\b(deactivate|close|delete) (account|profile)\b|\b(sign|log) ?out\b|\blogout\b"),
    ("agreement", r"\b(i agree|accept (all|terms)|agree and continue|sign (the )?(contract|agreement))\b"),
    ("confirm", r"\b(confirm|submit|finish|complete (order|purchase|payment|registration|booking|application|"
                r"enrol?ment|sign ?up)|register now|apply now|submit application|send application)\b"),
]
_CONSEQUENTIAL_RE = [(cat, re.compile(rx, re.I)) for cat, rx in _CONSEQUENTIAL]
_RISKY_URL_RE = re.compile(r"/(logout|signout|sign-out|log-out|delete|unsubscribe|checkout/(place|confirm))\b", re.I)
_SENSITIVE_AUTOCOMPLETE = ("cc-", "one-time-code", "current-password", "new-password")


def _element_text(el: Optional[PageElement]) -> str:
    if el is None:
        return ""
    return " ".join(str(x) for x in (el.name, el.attrs.get("form", ""), el.attrs.get("href", ""), el.attrs.get("value", "")) if x)


def _is_sensitive_field(el: Optional[PageElement]) -> bool:
    if el is None:
        return False
    ac = str(el.attrs.get("autocomplete", "")).lower()
    return bool(el.attrs.get("sensitive")) or str(el.attrs.get("type", "")).lower() == "password" \
        or any(ac.startswith(p) for p in _SENSITIVE_AUTOCOMPLETE)


_NOT_A_SUBMISSION_RE = re.compile(r"\b(sign ?in|log ?in|next|continue|search|go|find|filter|apply filters?)\b", re.I)


def _submits_data_form(el: PageElement) -> bool:
    """A submit control of a form with two or more data fields (registration, application, contact …).
    Sign-in steps, search and filter forms are not consequential submissions."""
    try:
        n = int(el.attrs.get("submits") or 0)
    except (TypeError, ValueError):
        return False
    return n >= 2 and not _NOT_A_SUBMISSION_RE.search(el.name or "")


def _consequential_category(text: str) -> Optional[str]:
    for cat, rx in _CONSEQUENTIAL_RE:
        if rx.search(text):
            return cat
    return None


def classify_action(action: Any, snapshot: PageSnapshot, focus_ref: Optional[str] = None,
                    intended_hosts: Iterable[str] = ()) -> PolicyDecision:
    """``focus_ref``: element last typed into (Enter submits it).
    ``intended_hosts``: hosts the user named in their own instruction (internal-network allowlist)."""
    kind = getattr(action, "action", "")
    if kind in ("navigate", "new_tab", "read_document"):
        url = getattr(action, "url", "") or ""
        if url:
            net = classify_url(url, intended_hosts)
            if net.level == NetLevel.BLOCK:
                return PolicyDecision(PolicyLevel.DENY, f"{net.reason}; such addresses are never opened", "network")
            if net.level == NetLevel.CONFIRM:
                return PolicyDecision(PolicyLevel.CONFIRM, f"{net.reason} — opening it needs your approval",
                                      "internal-network")
    if kind in ("read", "scroll", "wait", "switch_tab", "go_back", "ask_user", "done", "fail"):
        return PolicyDecision(PolicyLevel.ALLOW, "read-only or control action")

    if kind in ("navigate", "new_tab"):
        url = getattr(action, "url", "") or ""
        if url and _AD_URL_RE.search(url):
            return PolicyDecision(PolicyLevel.DENY, "This is an advertising/click-tracking link; ads are never opened", "ad")
        if url and _RISKY_URL_RE.search(url):
            return PolicyDecision(PolicyLevel.CONFIRM, f"Opening {url} may sign you out or change data", "account")
        return PolicyDecision(PolicyLevel.ALLOW, "navigation")

    element = snapshot.element(getattr(action, "ref", "") or "") if hasattr(action, "ref") else None
    if element is not None and element.attrs.get("ad") and not element.attrs.get("skip_ad") \
            and kind in ("click", "check", "select", "download", "type", "press"):
        return PolicyDecision(PolicyLevel.DENY,
                              f"'{element.name or element.ref}' is an advertisement or sponsored link; ads are never clicked",
                              "ad")

    if kind == "fill_form":
        for f in getattr(action, "fields", []) or []:
            el = snapshot.element(f.ref)
            if el is not None and el.attrs.get("ad") and not el.attrs.get("skip_ad"):
                return PolicyDecision(PolicyLevel.DENY, f"'{el.name or el.ref}' is an advertisement; ads are never used",
                                      "ad")
            if _is_sensitive_field(el):
                return PolicyDecision(PolicyLevel.USER_ONLY,
                                      f"'{el.name or el.ref}' holds a password, payment card or one-time code; "
                                      "DirectAct never types those.", "credentials")
        return PolicyDecision(PolicyLevel.ALLOW, "filling ordinary fields (nothing is submitted)")

    if kind == "upload":
        name = element.name if element else getattr(action, "ref", "")
        return PolicyDecision(PolicyLevel.CONFIRM,
                              f"Attaching '{getattr(action, 'file', '')}' to '{name}' gives this website a copy of the "
                              "file", "upload")

    if kind == "type":
        if _is_sensitive_field(element):
            return PolicyDecision(PolicyLevel.USER_ONLY,
                                  "This field holds a password, payment card or one-time code; DirectAct never types those.",
                                  "credentials")
        if getattr(action, "submit", False):
            cat = _consequential_category(_element_text(element))
            if cat:
                return PolicyDecision(PolicyLevel.CONFIRM, f"Submitting '{element.name if element else ''}' ({cat})", cat)
        return PolicyDecision(PolicyLevel.ALLOW, "typing into an ordinary field")

    if kind == "read_document":
        url = getattr(action, "url", "") or ""
        if url and _RISKY_URL_RE.search(url):
            return PolicyDecision(PolicyLevel.CONFIRM, f"Fetching {url} may sign you out or change data", "account")
        return PolicyDecision(PolicyLevel.ALLOW, "reading a document")

    if kind == "download":
        # Downloading a file is allowed (executables are refused by the executor);
        # a download button that also buys/pays/submits still needs confirmation.
        cat = _consequential_category(_element_text(element))
        if cat:
            label = element.name if element else getattr(action, "ref", "")
            return PolicyDecision(PolicyLevel.CONFIRM, f"'{label}' looks like a {cat} action with external effect", cat)
        return PolicyDecision(PolicyLevel.ALLOW, "file download")

    if kind in ("click", "check", "select"):
        cat = _consequential_category(_element_text(element))
        if cat == "send" and element is not None and element.role == "link" and element.attrs.get("href") \
                and not _RISKY_URL_RE.search(str(element.attrs.get("href"))):
            cat = None      # a "Reply"/"Forward" LINK only opens a composer; the later Send button is confirmed
        if cat:
            label = element.name if element else getattr(action, "ref", "")
            return PolicyDecision(PolicyLevel.CONFIRM, f"'{label}' looks like a {cat} action with external effect", cat)
        if kind == "click" and element is not None and _submits_data_form(element):
            return PolicyDecision(PolicyLevel.CONFIRM,
                                  f"'{element.name or element.ref}' submits a form with {element.attrs.get('submits')} "
                                  "fields to the website", "confirm")
        return PolicyDecision(PolicyLevel.ALLOW, "ordinary interaction")

    if kind == "press":
        if getattr(action, "key", "") in ("Enter", "Space") and focus_ref:
            focused = snapshot.element(focus_ref)
            cat = _consequential_category(_element_text(focused))
            if cat:
                return PolicyDecision(PolicyLevel.CONFIRM, f"Pressing Enter submits '{focused.name}' ({cat})", cat)
        return PolicyDecision(PolicyLevel.ALLOW, "key press")

    return PolicyDecision(PolicyLevel.CONFIRM, f"Unrecognized action '{kind}'", "unknown")
