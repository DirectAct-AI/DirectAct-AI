"""Intelligent interactions on REAL Chrome (U4): ads are never clicked (Skip-ad is),
consent banners/dialogs are flagged, unexpected side effects are detected, CAPTCHA
hand-off is verified on the live page, and sign-in focuses the account field so
Chrome's own password manager can fill it (no password is ever read or typed)."""
import asyncio
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.services.browser.agent import BrowserAgent
from app.services.browser.inspector import inspect_page
from app.services.browser_session import ChromeLauncher
from app.services.hitl_manager import HumanInterventionManager
from app.services.task_lifecycle import TaskLifecycleManager, TaskState
from tests.test_browser_agent_real import ScriptedLLM, ref

EXE = ChromeLauncher().find_executable()
pytestmark = [pytest.mark.realtime, pytest.mark.skipif(EXE is None, reason="Google Chrome not installed")]

PORT = {}
PAGES = {
    "/results": """<title>Results</title><h1>Results for running shoes</h1>
      <div class="result ad-slot"><span>Sponsored</span><a href="/landing?gclid=1">BuyShoes Mega Sale</a></div>
      <div class="result"><a rel="sponsored" href="/partner">Partner store</a></div>
      <div class="result"><a href="/review">Running shoes review 2026</a></div>
      <div class="player"><button onclick="this.textContent='ad skipped';this.id='skipped'">Skip Ad</button></div>
      <div role="dialog" aria-modal="true"><p>We use cookies to improve your experience.</p>
        <button>Accept all cookies</button><button onclick="this.parentElement.remove()">Reject non-essential</button></div>""",
    "/review": "<title>Review</title><h1>Shoe review</h1><p>Best overall: Model X</p>",
    "/away": "<title>Away</title><button onclick=\"location.href='http://localhost:'+location.port+'/review'\">Show details</button>",
    "/captcha": """<title>Check</title><div id=cap><iframe src="about:blank#recaptcha" title="recaptcha" style="width:300px;height:80px"></iframe>
      <p>Verify you are human</p></div><p>Protected content: order 42 shipped</p>""",
    "/login": """<title>Sign in</title><form><input type=email autocomplete=username aria-label="Email address">
      <input type=password autocomplete=current-password aria-label="Password"><button>Sign in</button></form>""",
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]
        body = PAGES.get(path, "<title>Other</title><p>landing</p>")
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
    p = await (await browser.new_context()).new_page()
    yield p
    assert not p.is_closed()
    await browser.close()
    await pw.stop()


async def _noop(*_):
    return None


class ScriptedHuman:
    """Answers interventions; ``before_answer(req)`` lets a test act in 'Chrome' like a user would."""

    def __init__(self, hitl, answers, before_answer=None):
        self.hitl, self.answers, self.before, self.asked = hitl, list(answers), before_answer, []

    async def run(self):
        seen = set()
        while True:
            await asyncio.sleep(0.05)
            for req in self.hitl.pending_for_session("s"):
                if req.intervention_id in seen:
                    continue
                seen.add(req.intervention_id)
                self.asked.append((req.kind.value, req.title, req.message))
                if self.before:
                    await self.before(req)
                ans = self.answers.pop(0) if self.answers else "Cancel"
                self.hitl.submit_response(session_id="s", user_id="u", intervention_id=req.intervention_id, text=ans)


async def run_agent(page, llm, instruction, start_url, answers=(), before_answer=None):
    lifecycle = TaskLifecycleManager(emitter=_noop)
    hitl = HumanInterventionManager(lifecycle, timeout_seconds=5, emitter=_noop)
    task = lifecycle.create("s", "u", instruction)
    await lifecycle.transition(task.task_id, TaskState.RUNNING)
    human = ScriptedHuman(hitl, answers, before_answer)
    bot = asyncio.create_task(human.run())
    agent = BrowserAgent(llm=llm, hitl=hitl, lifecycle=lifecycle, emitter=_noop, max_steps=10)
    try:
        res = await agent.run(task_id=task.task_id, session_id="s", instruction=instruction, page=page,
                              start_url=start_url)
        return res, human
    finally:
        bot.cancel()


async def test_inspector_flags_ads_skip_ad_dialogs_and_consent(page, site):
    await page.goto(f"{site}/results")
    snap = await inspect_page(page)
    by_name = {e.name: e for e in snap.elements}
    assert by_name["BuyShoes Mega Sale"].attrs.get("ad") is True
    assert by_name["Partner store"].attrs.get("ad") is True
    assert not by_name["Running shoes review 2026"].attrs.get("ad")
    assert by_name["Skip Ad"].attrs.get("skip_ad") is True and not by_name["Skip Ad"].attrs.get("ad")
    assert by_name["Reject non-essential"].attrs.get("in_dialog") is True
    assert snap.signals["modal_open"] and snap.signals["consent_banner"]
    prompt = snap.to_prompt()
    assert "AD/SPONSORED(never click)" in prompt and "SKIP-AD(allowed)" in prompt and "consent banner" in prompt


async def test_ads_are_refused_skip_ad_allowed_organic_result_used(page, site):
    llm = ScriptedLLM([
        lambda p: {"action": "click", "ref": ref(p, "Reject non-essential"), "reason": "close cookie banner, expect it gone"},
        lambda p: {"action": "click", "ref": ref(p, "Skip Ad"), "reason": "skip the video ad"},
        lambda p: {"action": "click", "ref": ref(p, "BuyShoes Mega Sale"), "reason": "open first result"},
        lambda p: {"action": "click", "ref": ref(p, "Partner store"), "reason": "open sponsored partner"},
        lambda p: {"action": "click", "ref": ref(p, "Running shoes review 2026"), "reason": "open organic review"},
        lambda p: {"action": "done", "summary": "Best overall: Model X"},
    ], verify=lambda p: "Model X" in p)
    res, human = await run_agent(page, llm, "find a running shoe review", f"{site}/results")
    assert res.success and page.url.endswith("/review")
    refused = [h for h in res.history if h.startswith("REFUSED by policy")]
    assert len(refused) == 2 and all("advertisement or sponsored" in h for h in refused)
    assert any("Skip Ad" in h for h in res.history if h.startswith("Step"))
    assert human.asked == []           # ads are refused without bothering the user


async def test_click_into_local_network_is_undone(page, site):
    """SEC F-02: a page link/script that sends the agent to a host the user never named
    (here: localhost, a different origin than the user's 127.0.0.1 site) is refused and undone."""
    llm = ScriptedLLM([
        lambda p: {"action": "click", "ref": ref(p, "Show details"), "reason": "expand details on this page"},
        lambda p: {"action": "done", "summary": "stayed"},
    ], verify=lambda p: True)
    res, _ = await run_agent(page, llm, "show details", f"{site}/away")
    assert any(h.startswith("REFUSED by policy: the page tried to take the agent to localhost") for h in res.history)
    assert page.url.startswith(site) and page.url.endswith("/away")


async def test_captcha_handoff_is_verified_on_live_page(page, site):
    calls = []

    async def user_solves(req):
        calls.append(req.title)
        if len(calls) == 2:          # the user only really solves it on the second request
            await page.evaluate("document.getElementById('cap').remove()")

    llm = ScriptedLLM([lambda p: {"action": "done", "summary": "order 42 shipped"}], verify=lambda p: "order 42" in p)
    res, human = await run_agent(page, llm, "check my order status", f"{site}/captcha",
                                 answers=["Continue", "Continue"], before_answer=user_solves)
    assert res.success
    assert calls == ["CAPTCHA on the page", "CAPTCHA on the page — still showing"]
    assert any(h.startswith("Verified: the captcha on the page is no longer shown") for h in res.history)


async def test_sign_in_focuses_account_field_for_chrome_password_manager(page, site):
    focused = []

    async def user_signs_in(req):
        focused.append(await page.evaluate("document.activeElement && document.activeElement.getAttribute('aria-label')"))
        # the user picks a saved account in Chrome and signs in (simulated by leaving the page)
        await page.evaluate("location.href = '/review'")
        await page.wait_for_url("**/review")

    llm = ScriptedLLM([lambda p: {"action": "done", "summary": "signed in, Model X shown"}], verify=lambda p: True)
    res, human = await run_agent(page, llm, "log in to my account and open the review", f"{site}/login",
                                 answers=["Continue"], before_answer=user_signs_in)
    assert res.success
    assert focused == ["Email address"]
    kind, title, message = human.asked[0]
    assert kind == "authentication" and "saved sign-in" in message and "never read, type or store passwords" in message
    assert all("type" not in h.split("→")[0] for h in res.history if h.startswith("Step"))
