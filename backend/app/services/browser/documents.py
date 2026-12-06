"""Generic document understanding for the browser agent.

Reads PDFs, HTML and plain-text documents the user's browser can access
(fetched through the browser context, so the user's existing authorized
session is used without DirectAct ever reading cookies). Text keeps page
numbers so answers can cite "page N". Nothing here is site-specific.
"""
from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass, field
from html import unescape
from typing import Optional

MAX_DOCUMENT_BYTES = 25 * 1024 * 1024
MAX_DOWNLOAD_BYTES = 200 * 1024 * 1024
MAX_PAGES = 400
MAX_PAGE_CHARS = 20_000
PARSE_TIMEOUT_S = 45.0
DANGEROUS_EXTENSIONS = frozenset({
    ".exe", ".msi", ".bat", ".cmd", ".com", ".scr", ".ps1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".hta",
    ".jar", ".apk", ".dmg", ".pkg", ".app", ".sh", ".dll", ".lnk", ".reg", ".cpl", ".msix", ".appx", ".iso",
})


class DocumentError(RuntimeError):
    pass


@dataclass
class DocumentContent:
    kind: str                       # pdf | html | text
    pages: list[str] = field(default_factory=list)
    title: str = ""
    sha256: str = ""
    size: int = 0

    @property
    def page_count(self) -> int:
        return len(self.pages)

    def tagged_text(self, max_chars: int = 20000) -> str:
        out, used = [], 0
        for i, txt in enumerate(self.pages, 1):
            if not txt.strip():
                continue
            chunk = f"[page {i}] {txt.strip()}"
            if used + len(chunk) > max_chars:
                out.append(chunk[: max(0, max_chars - used)] + " …")
                break
            out.append(chunk)
            used += len(chunk)
        return "\n".join(out)

    def passages(self, query: Optional[str], pages: Optional[str] = None, max_chars: int = 6000) -> str:
        """Most relevant pages first (by query-term overlap), each tagged with its page number."""
        selected = _page_selection(pages, self.page_count)
        idx = selected or list(range(1, self.page_count + 1))
        terms = [t for t in re.findall(r"[a-z0-9]{3,}", (query or "").lower())]
        if terms and not selected:
            scored = [(sum(self.pages[i - 1].lower().count(t) for t in terms), i) for i in idx]
            hits = [i for s, i in sorted(scored, key=lambda x: (-x[0], x[1])) if s > 0]
            idx = hits or idx
        out, used = [], 0
        for i in idx:
            txt = " ".join(self.pages[i - 1].split())
            if not txt:
                continue
            chunk = f"[page {i}/{self.page_count}] {txt}"
            if used + len(chunk) > max_chars:
                out.append(chunk[: max(200, max_chars - used)] + " …")
                break
            out.append(chunk)
            used += len(chunk)
        return "\n".join(out) or "(the document contains no extractable text — it may be scanned images)"


def _page_selection(spec: Optional[str], count: int) -> list[int]:
    if not spec:
        return []
    pages: list[int] = []
    for part in re.split(r"[,\s]+", spec.strip()):
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", part)
        if not m:
            continue
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        pages.extend(p for p in range(min(a, b), max(a, b) + 1) if 1 <= p <= count)
    return list(dict.fromkeys(pages))[:MAX_PAGES]


def sniff_kind(data: bytes, mime: Optional[str], name: Optional[str]) -> str:
    mime = (mime or "").split(";")[0].strip().lower()
    low = (name or "").lower()
    if data[:5] == b"%PDF-" or mime == "application/pdf" or low.endswith(".pdf"):
        return "pdf"
    if mime in ("text/html", "application/xhtml+xml") or low.endswith((".html", ".htm")) or \
            data[:200].lstrip().lower().startswith((b"<!doctype html", b"<html")):
        return "html"
    if mime.startswith("text/") or mime in ("application/json", "application/xml") or \
            low.endswith((".txt", ".md", ".csv", ".json", ".xml", ".log")):
        return "text"
    return "unknown"


def extract_document(data: bytes, mime: Optional[str] = None, name: Optional[str] = None) -> DocumentContent:
    if len(data) > MAX_DOCUMENT_BYTES:
        raise DocumentError(f"Document is larger than {MAX_DOCUMENT_BYTES // (1024 * 1024)} MB")
    kind = sniff_kind(data, mime, name)
    doc = DocumentContent(kind=kind, sha256=hashlib.sha256(data).hexdigest(), size=len(data))
    if kind == "pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:  # pragma: no cover
            raise DocumentError("PDF support requires the 'pypdf' package") from exc
        try:
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted:
                try:
                    reader.decrypt("")
                except Exception as exc:
                    raise DocumentError("The PDF is password-protected; please open it yourself.") from exc
            for page in reader.pages[:MAX_PAGES]:
                doc.pages.append((page.extract_text() or "")[:MAX_PAGE_CHARS])
            meta = reader.metadata
            doc.title = (meta.title if meta and meta.title else "") or ""
        except DocumentError:
            raise
        except Exception as exc:
            raise DocumentError(f"Could not read the PDF: {exc}") from exc
    elif kind == "html":
        html = data.decode("utf-8", errors="replace")
        m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
        doc.title = unescape(m.group(1)).strip() if m else ""
        html = re.sub(r"(?is)<(script|style|noscript|template)[^>]*>.*?</\1>", " ", html)
        text = unescape(re.sub(r"(?s)<[^>]+>", " ", html))
        doc.pages = _split_pages(" ".join(text.split()))
    elif kind == "text":
        doc.pages = _split_pages(data.decode("utf-8", errors="replace"))
    else:
        raise DocumentError(f"Unsupported document type ({mime or name or 'unknown'})")
    return doc


def _split_pages(text: str, size: int = 3000) -> list[str]:
    """Plain/HTML text has no pages: split into ~3000-character sections."""
    return [text[i:i + size] for i in range(0, len(text), size)][:MAX_PAGES] or [""]


def safe_filename(name: str) -> str:
    name = re.sub(r"[^\w.\- ]+", "_", (name or "download").strip())[:150].strip(" .")
    return name or "download"


def is_dangerous_filename(name: str) -> bool:
    low = (name or "").lower()
    return any(low.endswith(ext) for ext in DANGEROUS_EXTENSIONS)


async def extract_document_async(data: bytes, mime: Optional[str] = None, name: Optional[str] = None,
                                 timeout: float = PARSE_TIMEOUT_S) -> DocumentContent:
    """Parse off the event loop with a time limit, so a hostile or huge PDF cannot freeze
    the server (pypdf additionally caps decompression output internally)."""
    import asyncio
    try:
        return await asyncio.wait_for(asyncio.to_thread(extract_document, data, mime, name), timeout)
    except asyncio.TimeoutError as exc:
        raise DocumentError(f"Reading the document took longer than {int(timeout)} s — it was skipped.") from exc
