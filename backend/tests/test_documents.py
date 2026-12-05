"""Generic document understanding + document actions policy (U3)."""
import pytest

from app.services.browser.documents import (
    DocumentError, extract_document, is_dangerous_filename, safe_filename, sniff_kind,
)
from app.services.browser.actions import parse_action
from app.services.browser.action_policy import PolicyLevel, classify_action
from app.services.browser.inspector import PageSnapshot
from tests.pdf_fixture import make_pdf


def test_pdf_pages_and_references():
    pdf = make_pdf(["Introduction to the annual report", "Revenue grew 12 percent in Q3",
                    "Outlook: hiring freeze until March"], title="Annual Report 2026")
    doc = extract_document(pdf, "application/pdf", "report.pdf")
    assert doc.kind == "pdf" and doc.page_count == 3 and doc.title == "Annual Report 2026"
    passages = doc.passages("what happened to revenue?")
    assert passages.startswith("[page 2/3]") and "Revenue grew 12 percent" in passages
    only = doc.passages(None, pages="3")
    assert only.startswith("[page 3/3]") and "Revenue" not in only
    tagged = doc.tagged_text()
    assert "[page 1]" in tagged and "[page 3]" in tagged and len(doc.sha256) == 64


def test_html_and_text_documents():
    html = b"<html><head><title>Help</title><script>evil()</script></head><body><h1>Refunds</h1><p>Within 30 days.</p></body></html>"
    doc = extract_document(html, "text/html; charset=utf-8", "help")
    assert doc.kind == "html" and doc.title == "Help" and "evil" not in doc.tagged_text()
    assert "Within 30 days" in doc.passages("refund")
    txt = extract_document(b"line one\nline two", None, "notes.txt")
    assert txt.kind == "text" and "line two" in txt.passages(None)


def test_unsupported_and_oversized():
    with pytest.raises(DocumentError):
        extract_document(b"\x00\x01binary", "application/octet-stream", "blob.bin")
    assert sniff_kind(b"%PDF-1.7", None, None) == "pdf"


def test_filenames():
    assert is_dangerous_filename("setup.EXE") and is_dangerous_filename("x.ps1")
    assert not is_dangerous_filename("invoice.pdf")
    assert "/" not in safe_filename("../../etc/passwd") and not safe_filename("../x").startswith(".")
    assert "/" not in safe_filename("a/b\\c.pdf")


def _snap():
    return PageSnapshot(url="https://docs.test/", title="Docs", text="", headings=[], elements=[], signals={},
                        scroll={})


def test_document_actions_parse_and_policy():
    a = parse_action({"action": "read_document", "query": "refund policy", "pages": "1-2"})
    assert classify_action(a, _snap()).level == PolicyLevel.ALLOW
    d = parse_action({"action": "download", "ref": "e3"})
    assert classify_action(d, _snap()).level == PolicyLevel.ALLOW
    risky = parse_action({"action": "read_document", "url": "https://docs.test/logout"})
    assert classify_action(risky, _snap()).level == PolicyLevel.CONFIRM
