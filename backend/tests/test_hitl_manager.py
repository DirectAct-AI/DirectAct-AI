"""Deterministic tests for the task state machine + Human Intervention Manager (mock clock)."""
import asyncio

import pytest

from app.services.task_lifecycle import TaskLifecycleManager, TaskState, InvalidTransition
from app.services.hitl_manager import (
    HumanInterventionManager, InterventionKind, ManualClock, SubmitStatus, TaskTerminated,
    TIMEOUT_TERMINATION_MESSAGE,
)


class Recorder:
    def __init__(self):
        self.events = []

    async def __call__(self, session_id, payload):
        self.events.append((session_id, payload))

    def types(self):
        return [p["type"] for _, p in self.events]

    def last(self, type_):
        return [p for _, p in self.events if p["type"] == type_][-1]


@pytest.fixture
def env():
    rec = Recorder()
    clock = ManualClock()
    lifecycle = TaskLifecycleManager(emitter=rec)
    hitl = HumanInterventionManager(lifecycle, clock=clock, timeout_seconds=120, emitter=rec)
    return rec, clock, lifecycle, hitl


async def _start_task(lifecycle, session="s1", user="u1"):
    rec = lifecycle.create(session, user, "open youtube and play a video")
    await lifecycle.transition(rec.task_id, TaskState.RUNNING)
    return rec


async def _ask(hitl, task_id, **kw):
    params = dict(kind=InterventionKind.CLARIFICATION, title="Which video?",
                  message="I could not identify the video. Please give its name or link.")
    params.update(kw)
    t = asyncio.create_task(hitl.request(task_id, **params))
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    return t


def _pending_id(hitl, session="s1"):
    pending = hitl.pending_for_session(session)
    assert len(pending) == 1
    return pending[0].intervention_id


async def test_reply_within_window_resumes_from_checkpoint(env):
    rec, clock, lifecycle, hitl = env
    task = await _start_task(lifecycle)
    lifecycle.save_checkpoint(task.task_id, step=3, url="https://www.youtube.com")
    waiter = await _ask(hitl, task.task_id)
    assert lifecycle.get(task.task_id).state == TaskState.WAITING_FOR_USER
    iid = _pending_id(hitl)
    await clock.advance(60)
    res = hitl.submit_response(session_id="s1", user_id="u1", intervention_id=iid, text="  lofi hip hop radio ", channel="voice")
    assert res.status == SubmitStatus.ACCEPTED
    response = await waiter
    assert response.text == "lofi hip hop radio" and response.channel == "voice"
    record = lifecycle.get(task.task_id)
    assert record.state == TaskState.RUNNING
    assert record.checkpoint["step"] == 3 and record.checkpoint["url"] == "https://www.youtube.com"
    states = [h[0] for h in record.history]
    assert states[-4:] == ["needs_user_input", "waiting_for_user", "resuming", "running"]
    assert hitl.pending_for_session("s1") == []
    # timer cancelled: advancing past the deadline changes nothing
    await clock.advance(120)
    assert lifecycle.get(task.task_id).state == TaskState.RUNNING
    req_evt = rec.last("intervention_requested")
    assert req_evt["timeout_seconds"] == 120 and req_evt["speak_text"]
    assert rec.last("intervention_resolved")["outcome"] == "answered"


async def test_no_reply_terminates_after_exactly_120_seconds(env):
    rec, clock, lifecycle, hitl = env
    task = await _start_task(lifecycle)
    waiter = await _ask(hitl, task.task_id)
    await clock.advance(119.999)
    assert not waiter.done()
    assert lifecycle.get(task.task_id).state == TaskState.WAITING_FOR_USER
    await clock.advance(0.001)
    with pytest.raises(TaskTerminated) as exc:
        await waiter
    assert exc.value.user_message == TIMEOUT_TERMINATION_MESSAGE
    record = lifecycle.get(task.task_id)
    assert record.state == TaskState.TERMINATED and record.error == TIMEOUT_TERMINATION_MESSAGE
    resolved = rec.last("intervention_resolved")
    assert resolved["outcome"] == "timed_out" and resolved["message"] == TIMEOUT_TERMINATION_MESSAGE
    assert rec.last("task_state_changed")["state"] == "terminated"


async def test_stale_and_late_responses_cannot_resume(env):
    _, clock, lifecycle, hitl = env
    task = await _start_task(lifecycle)
    waiter = await _ask(hitl, task.task_id)
    iid = _pending_id(hitl)
    await clock.advance(120)
    with pytest.raises(TaskTerminated):
        await waiter
    late = hitl.submit_response(session_id="s1", user_id="u1", intervention_id=iid, text="here it is")
    assert late.status == SubmitStatus.EXPIRED
    assert lifecycle.get(task.task_id).state == TaskState.TERMINATED
    assert hitl.submit_response(session_id="s1", user_id="u1", intervention_id="nope", text="x").status == SubmitStatus.NOT_FOUND


async def test_duplicate_reply_is_rejected(env):
    _, clock, lifecycle, hitl = env
    task = await _start_task(lifecycle)
    waiter = await _ask(hitl, task.task_id)
    iid = _pending_id(hitl)
    assert hitl.submit_response(session_id="s1", user_id="u1", intervention_id=iid, text="first").accepted
    second = hitl.submit_response(session_id="s1", user_id="u1", intervention_id=iid, text="second")
    assert second.status == SubmitStatus.ALREADY_RESOLVED
    assert (await waiter).text == "first"
    third = hitl.submit_response(session_id="s1", user_id="u1", intervention_id=iid, text="third")
    assert third.status == SubmitStatus.ALREADY_RESOLVED


async def test_reply_from_other_session_user_or_task_is_rejected(env):
    _, clock, lifecycle, hitl = env
    task = await _start_task(lifecycle)
    waiter = await _ask(hitl, task.task_id)
    iid = _pending_id(hitl)
    assert hitl.submit_response(session_id="s2", user_id="u1", intervention_id=iid, text="x").status == SubmitStatus.WRONG_SESSION
    assert hitl.submit_response(session_id="s1", user_id="u2", intervention_id=iid, text="x").status == SubmitStatus.WRONG_SESSION
    assert hitl.submit_response(session_id="s1", user_id="u1", intervention_id=iid, text="x", task_id="other").status == SubmitStatus.WRONG_SESSION
    assert not waiter.done()
    assert lifecycle.get(task.task_id).state == TaskState.WAITING_FOR_USER
    await clock.advance(120)
    with pytest.raises(TaskTerminated):
        await waiter


async def test_invalid_replies_and_activity_never_extend_the_deadline(env):
    _, clock, lifecycle, hitl = env
    task = await _start_task(lifecycle)
    waiter = await _ask(hitl, task.task_id, kind=InterventionKind.CONFIRMATION, title="Send email?",
                        message="Confirm sending the email.", options=["Approve", "Deny"], allow_free_text=False)
    iid = _pending_id(hitl)
    for t in (30, 30, 30):  # activity at 30 s, 60 s, 90 s
        await clock.advance(t)
        assert hitl.submit_response(session_id="s1", user_id="u1", intervention_id=iid, text="   ").status == SubmitStatus.INVALID
        assert hitl.submit_response(session_id="s1", user_id="u1", intervention_id=iid, text="maybe later").status == SubmitStatus.INVALID
        assert hitl.submit_response(session_id="s1", user_id="u1", intervention_id=iid, text="ok", channel="smoke-signal").status == SubmitStatus.INVALID
    assert abs(hitl.seconds_remaining(iid) - 30) < 1e-9
    await clock.advance(30)
    with pytest.raises(TaskTerminated):
        await waiter


async def test_option_reply_is_case_insensitive(env):
    _, clock, lifecycle, hitl = env
    task = await _start_task(lifecycle)
    waiter = await _ask(hitl, task.task_id, kind=InterventionKind.CONFIRMATION, title="Buy?",
                        message="Confirm purchase.", options=["Approve", "Deny"], allow_free_text=False)
    iid = _pending_id(hitl)
    assert hitl.submit_response(session_id="s1", user_id="u1", intervention_id=iid, text="deny").accepted
    assert (await waiter).option == "Deny"


async def test_custom_validator(env):
    _, clock, lifecycle, hitl = env
    task = await _start_task(lifecycle)
    waiter = await _ask(hitl, task.task_id, validator=lambda t: None if t.startswith("http") else "Please send a link.")
    iid = _pending_id(hitl)
    bad = hitl.submit_response(session_id="s1", user_id="u1", intervention_id=iid, text="a cat video")
    assert bad.status == SubmitStatus.INVALID and bad.message == "Please send a link."
    assert hitl.submit_response(session_id="s1", user_id="u1", intervention_id=iid, text="https://youtu.be/x").accepted
    await waiter


async def test_user_cancel_while_waiting(env):
    rec, clock, lifecycle, hitl = env
    task = await _start_task(lifecycle)
    waiter = await _ask(hitl, task.task_id)
    iid = _pending_id(hitl)
    assert await lifecycle.stop(task.task_id, TaskState.CANCELLED, "Cancelled by user")
    with pytest.raises(TaskTerminated) as exc:
        await waiter
    assert exc.value.state == TaskState.CANCELLED
    assert rec.last("intervention_resolved")["outcome"] == "cancelled"
    assert hitl.submit_response(session_id="s1", user_id="u1", intervention_id=iid, text="x").status == SubmitStatus.ALREADY_RESOLVED
    assert not await lifecycle.stop(task.task_id, TaskState.CANCELLED, "again")


async def test_runner_cancellation_cleans_up(env):
    _, clock, lifecycle, hitl = env
    task = await _start_task(lifecycle)

    async def runner():
        await hitl.request(task.task_id, InterventionKind.CAPTCHA, "CAPTCHA", "Please solve the CAPTCHA in Chrome.")

    t = asyncio.create_task(runner())
    lifecycle.attach_runner(task.task_id, t)
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    assert len(hitl.pending_for_session("s1")) == 1
    await lifecycle.stop(task.task_id, TaskState.CANCELLED, "Cancelled by user")
    with pytest.raises((asyncio.CancelledError, TaskTerminated)):
        await t
    assert hitl.pending_for_session("s1") == []
    assert lifecycle.get(task.task_id).state == TaskState.CANCELLED


async def test_one_pending_intervention_per_task(env):
    _, clock, lifecycle, hitl = env
    task = await _start_task(lifecycle)
    waiter = await _ask(hitl, task.task_id)
    with pytest.raises(RuntimeError, match="already has a pending intervention"):
        await hitl.request(task.task_id, InterventionKind.OTHER, "Again", "Second question")
    assert len(hitl.pending_for_session("s1")) == 1
    await clock.advance(120)
    with pytest.raises(TaskTerminated):
        await waiter


async def test_terminal_task_cannot_request_or_transition(env):
    _, clock, lifecycle, hitl = env
    task = await _start_task(lifecycle)
    await lifecycle.transition(task.task_id, TaskState.COMPLETED)
    with pytest.raises(TaskTerminated):
        await hitl.request(task.task_id, InterventionKind.OTHER, "x", "y")
    with pytest.raises(InvalidTransition):
        await lifecycle.transition(task.task_id, TaskState.RUNNING)


async def test_intervention_survives_frontend_disconnect(env):
    _, clock, lifecycle, hitl = env

    async def broken_emitter(session_id, payload):
        raise ConnectionError("socket closed")

    lifecycle.set_emitter(broken_emitter)
    hitl.set_emitter(broken_emitter)
    task = await _start_task(lifecycle)
    waiter = await _ask(hitl, task.task_id)
    # UI reconnects later and fetches the still-pending request
    pending = hitl.pending_for_session("s1")
    assert len(pending) == 1 and pending[0].to_event_payload()["deadline_at"]
    await clock.advance(120)
    with pytest.raises(TaskTerminated):
        await waiter
    assert lifecycle.get(task.task_id).state == TaskState.TERMINATED
