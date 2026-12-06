"""A small multi-app sandbox website for end-to-end agent tests (local only, nothing leaves the machine).

Different kinds of sites behind one server, each with its own markup conventions so the agent cannot
rely on a shared form layout:
  /mail      webmail: a "What's new" overlay on first visit, Compose panel with a recipient box, a
             subject box and a rich-text (contenteditable) body, an inbox message to read and reply to
  /register  multi-field workshop registration (text, email, phone, date, select, checkbox)
  /shop      product search and listing with prices (research / comparison)
  /report.pdf  a three-page PDF annual report
  /account   profile settings (display name)
Server-side state (sent mail, registrations, profile) is exposed through ``SandboxState``.
"""
from __future__ import annotations

import html
import json
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from tests.pdf_fixture import make_pdf


@dataclass
class SandboxState:
    sent: list = field(default_factory=list)
    registrations: list = field(default_factory=list)
    profile: dict = field(default_factory=lambda: {"display_name": "Sam Taylor"})
    lock: threading.Lock = field(default_factory=threading.Lock)


PRODUCTS = [
    ("Vistra 27-inch monitor", 289.00), ("Orbit 24-inch monitor", 149.99), ("Kestrel 27-inch monitor", 239.50),
    ("Nimbus 32-inch monitor", 399.00), ("Pulse 27-inch gaming monitor", 319.00), ("Kestrel USB-C dock", 89.00),
]

REPORT = make_pdf([
    "Northwind Annual Report 2025. Overview: revenue grew in every quarter.",
    "Quarterly revenue: Q1 4.1 million, Q2 4.6 million, Q3 5.2 million, Q4 5.9 million dollars.",
    "Outlook: the company plans to open two new offices in 2026.",
], title="Northwind Annual Report 2025")

_STYLE = "<style>body{font-family:sans-serif} .overlay{position:fixed;inset:0;background:#0008} " \
         ".box{background:#fff;margin:80px auto;width:420px;padding:20px} [contenteditable]{border:1px solid #999;" \
         "min-height:120px;padding:4px} .hidden{display:none}</style>"

HOME = (f"<title>Sandbox portal</title>{_STYLE}<h1>Sandbox portal</h1><ul><li><a href='/mail'>Webmail</a></li>"
        "<li><a href='/register'>Workshop registration</a></li><li><a href='/shop'>Shop</a></li>"
        "<li><a href='/report.pdf'>Annual report (PDF)</a></li><li><a href='/account'>My account</a></li></ul>")

MAIL = f"""<title>Inbox - Sandbox Mail</title>{_STYLE}
<header><b>Sandbox Mail</b> <button id=compose-btn>Compose</button> <a href='/mail/sent'>Sent</a></header>
<div class=overlay id=whatsnew role=dialog aria-modal=true><div class=box><h2>What's new</h2>
<p>Sandbox Mail now has a faster editor.</p><button onclick="document.getElementById('whatsnew').remove()">Got it</button></div></div>
<main><h1>Inbox</h1><table><tr><td><a href='/mail/msg/1'>Priya Raman</a></td><td>Workshop venue question</td></tr></table></main>
<section id=composer class=hidden aria-label='New message'>
  <h2>New message</h2>
  <div><input id=to aria-label='To recipients' autocomplete=off></div>
  <div><input id=subj name=subjectbox placeholder='Subject'></div>
  <div id=body contenteditable=true role=textbox aria-multiline=true aria-label='Message Body'></div>
  <button id=send>Send</button> <span id=status role=status></span>
</section>
<script>
document.getElementById('compose-btn').onclick = () => document.getElementById('composer').classList.remove('hidden');
document.getElementById('send').onclick = async () => {{
  const msg = {{to: document.getElementById('to').value, subject: document.getElementById('subj').value,
               body: document.getElementById('body').innerText}};
  if (!msg.to.includes('@')) {{ document.getElementById('status').innerText = 'Please enter a valid recipient.'; return; }}
  await fetch('/api/mail', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, body: JSON.stringify(msg)}});
  document.getElementById('composer').classList.add('hidden');
  document.querySelector('main').insertAdjacentHTML('afterbegin', '<p id=sent-note role=alert>Message sent to ' +
    msg.to.replace(/</g, '') + '.</p>');
}};
const q = new URLSearchParams(location.search);
if (q.get('to')) {{ document.getElementById('composer').classList.remove('hidden');
  document.getElementById('to').value = q.get('to'); document.getElementById('subj').value = q.get('subject') || ''; }}
</script>"""

MSG1 = (f"<title>Workshop venue question - Sandbox Mail</title>{_STYLE}<h1>Workshop venue question</h1>"
        "<p>From: Priya Raman &lt;priya.raman@sandbox.test&gt;</p>"
        "<article><p>Hi! Could you tell me which room the data workshop is in, and what time it starts?</p>"
        "<p>Thanks, Priya</p></article>"
        "<a href='/mail?to=priya.raman@sandbox.test&subject=Re:%20Workshop%20venue%20question'>Reply</a>")

REGISTER = f"""<title>Workshop registration</title>{_STYLE}<h1>Register for the data workshop</h1>
<form method=post action='/register' aria-label='Workshop registration'>
 <p><label>Full name <input name=fullname required></label></p>
 <p><label for=em>Email address</label> <input id=em name=email type=email required></p>
 <p><input name=tel type=tel placeholder='Mobile number'></p>
 <p><label>Preferred date <input name=date type=date required></label></p>
 <p><label>Session <select name=session><option value=''>Choose…</option><option>Morning (9:00)</option>
   <option>Afternoon (14:00)</option></select></label></p>
 <p><label><input type=checkbox name=diet value=veg> Vegetarian lunch</label></p>
 <p><button type=submit>Complete registration</button></p>
</form>"""

ACCOUNT_TMPL = """<title>My account</title>{style}<h1>Profile settings</h1><form method=post action='/account'>
<label>Display name <input name=display_name value="{name}"></label> <button>Save changes</button></form>{note}"""


def _shop(q: str) -> str:
    rows = [p for p in PRODUCTS if all(w in p[0].lower() for w in q.lower().split())] if q else PRODUCTS
    items = "".join(f"<li class=product><a href='/shop/item/{PRODUCTS.index(p)}'>{html.escape(p[0])}</a> "
                    f"<span class=price>${p[1]:.2f}</span></li>" for p in rows) or "<li>No products found</li>"
    return (f"<title>Shop{' - ' + html.escape(q) if q else ''}</title>{_STYLE}<h1>Sandbox Shop</h1>"
            f"<form action='/shop'><input name=q aria-label='Search the shop' value='{html.escape(q)}'><button>Search</button>"
            f"</form><ul>{items}</ul>")


def make_handler(state: SandboxState):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, body, ctype="text/html; charset=utf-8", status=200):
            data = body if isinstance(body, bytes) else body.encode()
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            if u.path == "/":
                return self._send(HOME)
            if u.path == "/mail":
                return self._send(MAIL)
            if u.path == "/mail/msg/1":
                return self._send(MSG1)
            if u.path == "/mail/sent":
                with state.lock:
                    rows = "".join(f"<li>To {html.escape(m['to'])}: <b>{html.escape(m['subject'])}</b></li>"
                                   for m in state.sent)
                return self._send(f"<title>Sent - Sandbox Mail</title><h1>Sent</h1><ul>{rows or '<li>Nothing sent</li>'}</ul>")
            if u.path == "/register":
                return self._send(REGISTER)
            if u.path == "/shop":
                return self._send(_shop(q.get("q", [""])[0]))
            if u.path.startswith("/shop/item/"):
                p = PRODUCTS[int(u.path.rsplit("/", 1)[-1])]
                return self._send(f"<title>{p[0]}</title><h1>{p[0]}</h1><p>Price: ${p[1]:.2f}</p><button>Add to cart</button>")
            if u.path == "/report.pdf":
                return self._send(REPORT, "application/pdf")
            if u.path == "/account":
                return self._send(ACCOUNT_TMPL.format(style=_STYLE, name=html.escape(state.profile["display_name"]),
                                                      note=""))
            if u.path == "/upload":
                return self._send(f"<title>Submit document</title>{_STYLE}<h1>Submit your document</h1>"
                                  "<form method=post action='/upload' enctype='multipart/form-data'>"
                                  "<label>Document <input type=file name=doc></label><button>Upload</button></form>")
            self._send("not found", "text/plain", 404)

        def do_POST(self):
            u = urlparse(self.path)
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            if u.path == "/api/mail":
                msg = json.loads(raw or b"{}")
                with state.lock:
                    state.sent.append(msg)
                return self._send("{}", "application/json")
            form = {k: v[0] for k, v in parse_qs(raw.decode(errors="replace")).items()}
            if u.path == "/register":
                missing = [k for k in ("fullname", "email", "date") if not form.get(k)]
                if missing:
                    return self._send(REGISTER.replace("<form", f"<p role=alert>Please fill in: {', '.join(missing)}</p><form"))
                with state.lock:
                    state.registrations.append(form)
                    ref = f"REG-{1041 + len(state.registrations)}"
                return self._send(f"<title>Registration confirmed</title><h1>Registration confirmed</h1>"
                                  f"<p>Thank you {html.escape(form['fullname'])}. Your reference is {ref}.</p>")
            if u.path == "/account":
                with state.lock:
                    state.profile["display_name"] = form.get("display_name", "")
                return self._send(ACCOUNT_TMPL.format(style=_STYLE, name=html.escape(state.profile["display_name"]),
                                                      note="<p role=status>Profile updated.</p>"))
            if u.path == "/upload":
                ok = b"filename=" in raw
                return self._send(f"<title>Upload</title><p>{'Upload received.' if ok else 'No file.'}</p>")
            self._send("not found", "text/plain", 404)

        def log_message(self, *a):
            pass

    return Handler


def start_sandbox():
    state = SandboxState()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_port}", state
