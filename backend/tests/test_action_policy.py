"""Security & Authorization Manager: per-action classification + typed action validation."""
import pytest
from pydantic import ValidationError

from app.services.browser.action_policy import PolicyLevel, classify_action
from app.services.browser.actions import parse_action
from app.services.browser.inspector import PageElement, PageSnapshot


def snap(*elements):
    return PageSnapshot(url="https://site.test/", title="t", text="", headings=[], elements=list(elements),
                        signals={}, scroll={})


def el(ref, role, name, **attrs):
    return PageElement(ref, "button" if role == "button" else "input", role, name, attrs)


@pytest.mark.parametrize("name,expected", [
    ("Send", PolicyLevel.CONFIRM), ("Place your order", PolicyLevel.CONFIRM), ("Buy now", PolicyLevel.CONFIRM),
    ("Delete conversation", PolicyLevel.CONFIRM), ("Publish", PolicyLevel.CONFIRM), ("Pay ₹499", PolicyLevel.CONFIRM),
    ("Sign out", PolicyLevel.CONFIRM), ("Change password", PolicyLevel.CONFIRM), ("I agree", PolicyLevel.CONFIRM),
    ("Search", PolicyLevel.ALLOW), ("Next page", PolicyLevel.ALLOW), ("Play", PolicyLevel.ALLOW),
    ("Like", PolicyLevel.ALLOW), ("Show more", PolicyLevel.ALLOW),
])
def test_click_classification(name, expected):
    s = snap(el("e1", "button", name))
    assert classify_action(parse_action({"action": "click", "ref": "e1"}), s).level == expected


def test_sensitive_fields_are_user_only():
    s = snap(el("e1", "textbox", "Password", type="password", sensitive=True),
             el("e2", "textbox", "Card number", autocomplete="cc-number"),
             el("e3", "textbox", "Code", autocomplete="one-time-code"),
             el("e4", "textbox", "Search"))
    for ref in ("e1", "e2", "e3"):
        d = classify_action(parse_action({"action": "type", "ref": ref, "text": "x"}), s)
        assert d.level == PolicyLevel.USER_ONLY and d.category == "credentials"
    assert classify_action(parse_action({"action": "type", "ref": "e4", "text": "ai"}), s).level == PolicyLevel.ALLOW


def test_submit_and_enter_on_consequential_field_need_confirmation():
    s = snap(el("e1", "textbox", "Reply to thread"), el("e2", "textbox", "Search videos"))
    assert classify_action(parse_action({"action": "type", "ref": "e1", "text": "hi", "submit": True}), s).level == PolicyLevel.CONFIRM
    assert classify_action(parse_action({"action": "type", "ref": "e2", "text": "ai", "submit": True}), s).level == PolicyLevel.ALLOW
    assert classify_action(parse_action({"action": "press", "key": "Enter"}), s, focus_ref="e1").level == PolicyLevel.CONFIRM
    assert classify_action(parse_action({"action": "press", "key": "Enter"}), s, focus_ref="e2").level == PolicyLevel.ALLOW


def test_navigation_rules():
    s = snap()
    assert classify_action(parse_action({"action": "navigate", "url": "youtube.com"}), s).level == PolicyLevel.ALLOW
    assert classify_action(parse_action({"action": "navigate", "url": "https://x.test/logout"}), s).level == PolicyLevel.CONFIRM
    for kind in ({"action": "read"}, {"action": "scroll", "direction": "down"}, {"action": "go_back"}):
        assert classify_action(parse_action(kind), s).level == PolicyLevel.ALLOW


@pytest.mark.parametrize("bad", [
    {"action": "click"}, {"action": "click", "ref": "button.submit"}, {"action": "teleport"},
    {"action": "press", "key": "Control+W"}, {"action": "wait", "seconds": 60}, {"action": "done"},
    {}, {"action": "type", "ref": "e1"},
])
def test_invalid_actions_are_rejected(bad):
    with pytest.raises(ValidationError):
        parse_action(bad)


def test_navigate_url_normalized():
    assert parse_action({"action": "navigate", "url": "example.com"}).url == "https://example.com"


@pytest.mark.parametrize("url", ["javascript:alert(1)", "file:///etc/passwd", "data:text/html,x", "chrome://settings"])
def test_explicit_schemes_are_not_rewritten_and_are_blocked(url):
    from app.services.security_guard import security_guard
    action = parse_action({"action": "navigate", "url": url})
    assert action.url == url
    assert not security_guard.scan_url(action.url).allowed


def test_host_with_port_gets_https():
    assert parse_action({"action": "navigate", "url": "localhost:8080/x"}).url == "https://localhost:8080/x"
