"""Memory recall + task continuation (Universal Agent Extension U2)."""
from datetime import datetime, timedelta

import pytest

from app.services.memory_context import detect_memory_intent, resume_context, time_window


@pytest.mark.parametrize("text,expected", [
    ("continue my previous task", "resume"),
    ("resume the unfinished download", "resume"),
    ("can you finish the form we started earlier?", "resume"),
    ("where did we leave off?", "resume"),
    ("what video did I watch yesterday?", "recall"),
    ("which document did you summarize last week", "recall"),
    ("what was the price you found earlier", "recall"),
    ("do you remember the job posting from before?", "recall"),
    ("open youtube and play lofi music", None),
    ("search for flights to Rome", None),
    ("open the page I visited yesterday", None),   # an action → browser task, not a recall answer
    ("what is the capital of France", None),
])
def test_detect_memory_intent_is_generic(text, expected):
    assert detect_memory_intent(text) == expected


def test_time_window():
    now = datetime(2026, 12, 5, 15, 0)
    assert time_window("what did I do yesterday", now) == datetime(2026, 12, 4)
    assert time_window("anything last week?", now) == now - timedelta(days=7)
    assert time_window("3 days ago", now) == now - timedelta(days=4)
    assert time_window("what did I read", now) is None


def test_resume_context_warns_state_may_be_stale():
    lines = resume_context(
        {"created_at": "2026-12-04T10:00:00Z", "status": "terminated", "error": "no reply in 120 s",
         "checkpoint": {"url": "https://shop.test/cart", "title": "Cart", "completed_actions": ["added item"],
                        "extracted": ["Total 20 EUR"]}},
        [{"kind": "user_response", "summary": "size M"}])
    text = "\n".join(lines)
    assert "OUTDATED" in text and "CURRENT page" in text and "re-submit" in text
    assert "added item" in text and "https://shop.test/cart" in text and "size M" in text and "Total 20 EUR" in text
