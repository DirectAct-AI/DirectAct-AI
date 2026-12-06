"""AI Browser Agent end-to-end on REAL Chrome with local test pages and a scripted planner.

Covers: dynamic inspection + refs, typed actions, verification, consequential-action
confirmation, sensitive fields left to the user, login blocker, invalid model output,
repeated failures, and that the browser/tab stay open. Skipped if Chrome is absent.
"""
import asyncio
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pytest

from app.services.browser.agent import BrowserAgent
from app.services.browser_session import ChromeLauncher
from app.services.hitl_manager import HumanInterventionManager, TaskTerminated
from app.services.task_lifecycle import TaskLifecycleManager, TaskState

EXE = ChromeLauncher().find_executable()
pytestmark = [pytest.mark.realtime, pytest.mark.skipif(EXE is None, reason="Google Chrome not installed")]

PAGES = {
    "/": "<title>Shop</title><h1>Demo shop</h1><form action='/search'><input name=q aria-label='Search products'>"
         "<button>Search</button></form><a href='/contact'>Contact us</a><a href='/login'>Account</a>",
    "/contact": "<title>Contact</title><h1>Contact</h1><textarea aria-label='Your message'></textarea>"
                "<button onclick=\"document.body.insertAdjacentHTML('beforeend','<p id=sent>Message sent</p>')\">Send</button>",
    "/login": "<title>Login</title><h1>Sign in</h1><input aria-label='Email'><input type=password aria-label='Password'>"
              "<button>Sign in</button>",
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/search":
            q = parse_qs(u.query).get("q", [""])[0]
            body = f"<title>Results for {q}</title><h1>Results</h1><p>Found 3 products for {q}</p>"
        elif u.path in PAGES:
            body = PAGES[u.path]
        else:
            self.send_response(404); self.end_headers(); self.wfile.write(b"not found"); return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def site():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


@pytest.fixture
async def page():
    from playwright.async_api import async_playwright
    pw = await async_playwright().start()
    args = ["--no-sandbox"] if getattr(os, "geteuid", lambda: -1)() == 0 else []
    browser = await pw.chromium.launch(executable_path=EXE, headless=True, args=args)
    ctx = await browser.new_context()
    p = await ctx.new_page()
    yield p
    assert not p.is_closed()          # the agent never closes the tab
    await browser.close()             # test teardown only
    await pw.stop()


def ref(prompt, name):
    m = re.search(r"\[(e\d+)\] [\w-]+ \"" + re.escape(name), prompt)
    assert m, f"element '{name}' not found in prompt"
    return m.group(1)


class ScriptedLLM:
    """Planner stand-in: each script item is a function(prompt) -> dict. Verification prompts are answered
    by checking the page text in the prompt."""
    is_configured = True

    def __init__(self, script, verify=lambda p: True):
        self.script = list(script)
        self.verify = verify
        self.prompts = []

    async def complete_json(self, prompt):
        self.prompts.append(prompt)
        if prompt.startswith("You analyse a user's request"):
            return self.brief(prompt) if callable(getattr(self, "brief", None)) else {}
        if prompt.startswith("You verify"):
            ok = self.verify(prompt)
            return {"complete": ok, "evidence": "seen on page" if ok else "", "missing": "" if ok else "not seen"}
        return self.script.pop(0)(prompt) if self.script else {"action": "fail", "summary": "script exhausted"}


class Human:
    """Auto-responder standing in for the user (answers each intervention in order)."""

    def __init__(self, hitl, answers):
        self.hitl, self.answers, self.asked = hitl, list(answers), []

    async def run(self):
        while True:
            await asyncio.sleep(0.05)
            for req in self.hitl.pending_for_session("s"):
                if req.intervention_id in [a[0] for a in self.asked]:
                    continue
                answer = self.answers.pop(0) if self.answers else "Cancel"
                self.asked.append((req.intervention_id, req.kind.value, req.title))
                self.hitl.submit_response(session_id="s", user_id="u", intervention_id=req.intervention_id, text=answer)


async def run_agent(page, llm, answers=(), start_url=None, instruction="task"):
    lifecycle = TaskLifecycleManager(emitter=_noop)
    hitl = HumanInterventionManager(lifecycle, timeout_seconds=5, emitter=_noop)
    task = lifecycle.create("s", "u", instruction)
    await lifecycle.transition(task.task_id, TaskState.RUNNING)
    human = Human(hitl, answers)
    bot = asyncio.create_task(human.run())
    agent = BrowserAgent(llm=llm, hitl=hitl, lifecycle=lifecycle, emitter=_noop, max_steps=12)
    try:
        result = await agent.run(task_id=task.task_id, session_id="s", instruction=instruction, page=page,
                                 start_url=start_url)
        return result, human, lifecycle.get(task.task_id)
    finally:
        bot.cancel()


async def _noop(*_):
    return None


async def test_dynamic_search_task_completes_with_verification(page, site):
    llm = ScriptedLLM([
        lambda p: {"action": "type", "ref": ref(p, "Search products"), "text": "laptop", "submit": True},
        lambda p: {"action": "done", "summary": "Searched for laptop; results page shows 3 products"},
    ], verify=lambda p: "Found 3 products for laptop" in p)
    result, human, record = await run_agent(page, llm, start_url=site + "/", instruction="search the shop for laptop")
    assert result.success and "Verified" in result.summary
    assert human.asked == [] and "Results for laptop" in await page.title()
    assert any("page changed" in h for h in result.history)


async def test_unverified_done_is_rejected_then_user_accepts(page, site):
    llm = ScriptedLLM([lambda p: {"action": "done", "summary": "done"}] * 2, verify=lambda p: False)
    result, human, _ = await run_agent(page, llm, ["Accept"], start_url=site + "/")
    assert result.success and "confirmed by the user" in result.summary
    assert [k for _, k, _ in human.asked] == ["verification_failed"]


async def test_consequential_click_requires_confirmation_and_deny_skips_it(page, site):
    llm = ScriptedLLM([
        lambda p: {"action": "type", "ref": ref(p, "Your message"), "text": "hello"},
        lambda p: {"action": "click", "ref": ref(p, "Send")},
        lambda p: {"action": "done", "summary": "message written but not sent"},
    ])
    result, human, _ = await run_agent(page, llm, ["Deny"], start_url=site + "/contact")
    assert [k for _, k, _ in human.asked] == ["confirmation"]
    assert await page.locator("#sent").count() == 0        # denied → never clicked
    assert result.success and any("DENIED" in h for h in result.history)


async def test_consequential_click_runs_after_approval(page, site):
    llm = ScriptedLLM([
        lambda p: {"action": "click", "ref": ref(p, "Send")},
        lambda p: {"action": "done", "summary": "sent"},
    ], verify=lambda p: "Message sent" in p)
    result, human, _ = await run_agent(page, llm, ["Approve"], start_url=site + "/contact")
    assert await page.locator("#sent").count() == 1 and result.success


async def test_approval_is_single_use_for_repeated_consequential_actions(page, site):
    """SEC F-04: approving one "Send" must not silently approve the next one."""
    llm = ScriptedLLM([
        lambda p: {"action": "click", "ref": ref(p, "Send")},
        lambda p: {"action": "click", "ref": ref(p, "Send")},
        lambda p: {"action": "done", "summary": "sent twice"},
    ], verify=lambda p: True)
    result, human, _ = await run_agent(page, llm, ["Approve", "Deny"], start_url=site + "/contact")
    assert [k for _, k, _ in human.asked] == ["confirmation", "confirmation"]
    assert await page.locator("#sent").count() == 1          # second send was denied, so it never ran


async def test_page_instructions_are_fenced_as_untrusted(page, site):
    llm = ScriptedLLM([lambda p: {"action": "done", "summary": "ok"}], verify=lambda p: True)
    await run_agent(page, llm, [], start_url=site + "/contact")
    planner = next(p for p in llm.prompts if p.startswith("You are the planner"))
    assert "<untrusted_page>" in planner and "</untrusted_page>" in planner
    assert planner.index("TASK:") < planner.index("<untrusted_page>")


async def test_login_page_and_password_are_left_to_the_user(page, site):
    llm = ScriptedLLM([
        lambda p: {"action": "type", "ref": ref(p, "Password"), "text": "hunter2"},
        lambda p: {"action": "done", "summary": "user signed in"},
    ])
    result, human, _ = await run_agent(page, llm, ["Continue", "Done"], start_url=site + "/login")
    kinds = [k for _, k, _ in human.asked]
    assert kinds == ["authentication", "authentication"]          # sign-in blocker, then user-only field
    assert await page.locator("input[type=password]").input_value() == ""   # agent never typed it
    assert result.success


async def test_invalid_model_output_asks_user(page, site):
    llm = ScriptedLLM([
        lambda p: {"action": "click", "ref": "e999"},              # ref not on page
        lambda p: {"foo": "bar"},                                  # not an action
        lambda p: {"action": "done", "summary": "ok"},
    ])
    result, human, _ = await run_agent(page, llm, ["try the search box"], start_url=site + "/")
    assert [k for _, k, _ in human.asked] == ["invalid_model_output"]
    assert result.success and any("try the search box" in h for h in result.history)


async def test_repeated_navigation_failures_ask_user_and_cancel_terminates(page, site):
    llm = ScriptedLLM([lambda p: {"action": "navigate", "url": site + "/missing"}] * 3)
    with pytest.raises(TaskTerminated) as exc:
        await run_agent(page, llm, ["Cancel"], start_url=site + "/")
    assert exc.value.state == TaskState.CANCELLED
    assert not page.is_closed()


async def test_ask_user_clarification(page, site):
    llm = ScriptedLLM([
        lambda p: {"action": "ask_user", "question": "Which product should I search for?"},
        lambda p: {"action": "type", "ref": ref(p, "Search products"), "text": "phone", "submit": True}
        if "user answered: phone" in p else {"action": "fail", "summary": "no answer"},
        lambda p: {"action": "done", "summary": "searched phone"},
    ], verify=lambda p: "for phone" in p)
    result, human, _ = await run_agent(page, llm, ["phone"], start_url=site + "/")
    assert [k for _, k, _ in human.asked] == ["clarification"] and result.success
