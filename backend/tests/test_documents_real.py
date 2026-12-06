"""Documents on REAL Chrome: read a PDF with page references, download a file as an
artifact, refuse executables, and record everything in memory (U3)."""
import asyncio
import os
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_TMP = tempfile.mkdtemp(prefix="directact-docs-")
os.environ.setdefault("DATABASE_URL", f"sqlite+aiosqlite:///{_TMP}/docs.db")

import pytest  # noqa: E402

from app.core import database  # noqa: E402
from app.services import memory_hooks  # noqa: E402
from app.services.browser.actions import BrowserActionExecutor  # noqa: E402
from app.services.browser.agent import BrowserAgent  # noqa: E402
from app.services.browser_session import ChromeLauncher  # noqa: E402
from app.services.hitl_manager import HumanInterventionManager  # noqa: E402
from app.services.memory_service import memory_recorder, memory_service  # noqa: E402
from app.services.task_lifecycle import TaskLifecycleManager, TaskState  # noqa: E402
from tests.pdf_fixture import make_pdf  # noqa: E402
from tests.test_browser_agent_real import Human, ScriptedLLM, ref  # noqa: E402

EXE = ChromeLauncher().find_executable()
pytestmark = [pytest.mark.realtime, pytest.mark.skipif(EXE is None, reason="Google Chrome not installed")]

PDF = make_pdf(["Contract overview for ACME", "Termination: either party may end with 60 days notice",
                "Fees: 120 EUR per month"], title="ACME Contract")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            body, ctype, extra = (b"<title>Files</title><h1>Files</h1><a href='/contract.pdf'>Contract PDF</a>"
                                  b"<a href='/dl/contract.pdf' download>Download contract</a>"
                                  b"<a href='/dl/setup.exe' download>Download installer</a>"), "text/html", {}
        elif self.path == "/contract.pdf":
            body, ctype, extra = PDF, "application/pdf", {}
        elif self.path == "/redir-internal":
            self.send_response(302)
            self.send_header("Location", "http://169.254.169.254/latest/meta-data/")
            self.end_headers(); return
        elif self.path.startswith("/dl/"):
            name = self.path[4:]
            body = PDF if name.endswith(".pdf") else b"MZ fake exe"
            ctype, extra = "application/octet-stream", {"Content-Disposition": f"attachment; filename={name}"}
        else:
            self.send_response(404); self.end_headers(); return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        for k, v in extra.items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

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
    ctx = await browser.new_context(accept_downloads=True)
    p = await ctx.new_page()
    yield p
    assert not p.is_closed()
    await browser.close()
    await pw.stop()


async def _noop(*_):
    return None


async def _run(page, llm, instruction, start_url, user, answers=()):
    await database.init_db()
    lifecycle = TaskLifecycleManager(emitter=_noop)
    hitl = HumanInterventionManager(lifecycle, timeout_seconds=5, emitter=_noop)
    agent = BrowserAgent(llm=llm, hitl=hitl, lifecycle=lifecycle, emitter=_noop, max_steps=8,
                         executor=BrowserActionExecutor(artifact_root=os.path.join(_TMP, "artifacts")))
    memory_hooks.install(lifecycle=lifecycle, hitl=hitl, agent=agent)
    task = lifecycle.create("s", user, instruction)
    await lifecycle.transition(task.task_id, TaskState.RUNNING)
    human = Human(hitl, answers)
    bot = asyncio.create_task(human.run())
    try:
        result = await agent.run(task_id=task.task_id, session_id="s", instruction=instruction, page=page,
                                 start_url=start_url)
    finally:
        bot.cancel()
    await memory_recorder.flush()
    return result, task.task_id


async def test_read_pdf_with_page_references_and_memory(page, site):
    llm = ScriptedLLM([
        lambda p: {"action": "read_document", "query": "termination notice"},
        lambda p: {"action": "done", "summary": "The contract can be terminated with 60 days notice (page 2)."},
    ], verify=lambda p: "[page 2/3]" in p and "60 days notice" in p)
    result, task_id = await _run(page, llm, "what does the contract say about termination?",
                                 f"{site}/contract.pdf", "doc-user-1")
    assert result.success and result.verified
    assert any("[page 2/3] Termination" in e for e in result.extracted)
    hits = await memory_service.search("doc-user-1", "termination notice contract")
    doc_hit = next(h for h in hits if h.category == "artifact")
    assert "[page 2]" in doc_hit.snippet and doc_hit.source_url.endswith("/contract.pdf")
    detail = await memory_service.get_task("doc-user-1", task_id)
    arts = detail["artifacts"]
    assert arts and arts[0]["page_count"] == 3 and arts[0]["available"] is False   # read, not stored


async def test_download_keeps_artifact_and_refuses_executables(page, site):
    llm = ScriptedLLM([
        lambda p: {"action": "download", "ref": ref(p, "Download installer")},
        lambda p: {"action": "download", "ref": ref(p, "Download contract")},
        lambda p: {"action": "done", "summary": "Downloaded contract.pdf"},
    ])
    result, task_id = await _run(page, llm, "download the contract file", f"{site}/", "u",
                                 answers=["Skip the installer, download the contract instead"])
    assert result.success
    assert any("executable/installer" in h for h in result.history)
    detail = await memory_service.get_task("u", task_id)
    arts = detail["artifacts"]
    assert [a["filename"] for a in arts] == ["contract.pdf"]
    assert arts[0]["available"] is True and arts[0]["page_count"] == 3 and arts[0]["kind"] == "download"
    files = os.listdir(os.path.join(_TMP, "artifacts", "u", task_id))
    assert files == ["contract.pdf"]
    # deleting the task deletes the stored file too (artifact root is outside settings dir here → kept safe)
    assert await memory_service.delete_task("u", task_id)
    assert await memory_service.get_task("u", task_id) is None


async def test_document_fetch_never_follows_redirects_into_metadata(page, site):
    """SEC F-02: read_document follows redirects hop by hop through the network policy."""
    llm = ScriptedLLM([
        lambda p: {"action": "read_document", "url": f"{site}/redir-internal"},
        lambda p: {"action": "done", "summary": "could not read"},
    ], verify=lambda p: True)
    result, _ = await _run(page, llm, "read the report", f"{site}/", "u", answers=["Continue"])
    assert any("169.254.169.254" in h and "FAILED" in h for h in result.history)


async def test_download_refused_when_user_storage_quota_is_full(page, site, monkeypatch):
    """SEC-30: downloaded files count against a per-user quota."""
    from app.core.config import settings
    monkeypatch.setattr(settings, "max_artifact_bytes_per_user", 10)      # 10 bytes: any PDF exceeds it
    llm = ScriptedLLM([
        lambda p: {"action": "download", "ref": ref(p, "Download contract")},
        lambda p: {"action": "done", "summary": "tried"},
    ], verify=lambda p: True)
    result, task_id = await _run(page, llm, "download the contract file", f"{site}/", "u", answers=["Continue"])
    assert any("storage limit" in h for h in result.history), result.history
    folder = os.path.join(_TMP, "artifacts", "u", task_id)
    assert not os.path.exists(folder) or os.listdir(folder) == []
