"""Real-clock integration tests for the intervention timeout."""
import asyncio
import os
import time

import pytest

from app.services.task_lifecycle import TaskLifecycleManager, TaskState
from app.services.hitl_manager import (
    HumanInterventionManager, InterventionKind, SystemClock, TaskTerminated,
    DEFAULT_INTERVENTION_TIMEOUT_S, TIMEOUT_TERMINATION_MESSAGE,
)


async def _noop(session_id, payload):
    return None


async def _run(timeout_s: float, reply_after: float | None):
    lifecycle = TaskLifecycleManager(emitter=_noop)
    hitl = HumanInterventionManager(lifecycle, clock=SystemClock(), timeout_seconds=timeout_s, emitter=_noop)
    task = lifecycle.create("s", "u", "demo")
    await lifecycle.transition(task.task_id, TaskState.RUNNING)
    waiter = asyncio.create_task(hitl.request(task.task_id, InterventionKind.OTHER, "Need input", "Please reply."))
    await asyncio.sleep(0)
    started = time.monotonic()
    if reply_after is not None:
        await asyncio.sleep(reply_after)
        iid = hitl.pending_for_session("s")[0].intervention_id
        assert hitl.submit_response(session_id="s", user_id="u", intervention_id=iid, text="ok").accepted
    try:
        await waiter
        outcome = "answered"
    except TaskTerminated as exc:
        outcome = exc.user_message
    return outcome, time.monotonic() - started, lifecycle.get(task.task_id).state


@pytest.mark.realtime
async def test_real_timer_terminates_short_deadline():
    outcome, elapsed, state = await _run(0.5, None)
    assert outcome == TIMEOUT_TERMINATION_MESSAGE and state == TaskState.TERMINATED
    assert 0.45 <= elapsed < 1.5


@pytest.mark.realtime
async def test_real_timer_reply_before_deadline():
    outcome, elapsed, state = await _run(1.0, 0.2)
    assert outcome == "answered" and state == TaskState.RUNNING and elapsed < 0.9


@pytest.mark.realtime
@pytest.mark.skipif(os.getenv("RUN_FULL_120S_TEST") != "1", reason="set RUN_FULL_120S_TEST=1 to run the full 120 s test")
async def test_real_timer_full_120_seconds():
    assert DEFAULT_INTERVENTION_TIMEOUT_S == 120.0
    outcome, elapsed, state = await _run(DEFAULT_INTERVENTION_TIMEOUT_S, None)
    assert outcome == TIMEOUT_TERMINATION_MESSAGE and state == TaskState.TERMINATED
    assert 119.9 <= elapsed < 121.5
