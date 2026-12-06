"""DNS-pinning egress proxy for the Direct Act automation Chrome.

Every request the automation browser makes — navigations, redirects, sub-resources,
iframes, fetch/XHR, WebSockets, downloads and DevTools-issued document loads — is
sent through this proxy (Chrome flags: --proxy-server, --proxy-bypass-list=<-loopback>,
WebRTC limited to proxied UDP). For each connection the proxy:

  1. resolves the host itself (all A/AAAA answers),
  2. refuses if ANY answer is a metadata / link-local / reserved address,
  3. refuses loopback/private/CGNAT/ULA answers unless that exact host:port was
     granted (user-named or user-approved for a task, or the user's saved allowlist),
  4. connects to the validated IP it just checked (DNS pinning) — the browser never
     resolves the name itself, so a rebinding DNS answer cannot slip in later.

HTTPS is tunnelled with CONNECT, so TLS (SNI + certificate validation) stays end-to-end
between Chrome and the site. Plain HTTP requests are forwarded with their Host header.
"""
from __future__ import annotations

import asyncio
import ipaddress
import logging
import socket
from dataclasses import dataclass, field
from typing import Awaitable, Callable, Iterable, Optional

from app.services.browser.network_policy import NetLevel, _as_ip, _ip_level, normalize_host, _METADATA_HOSTS

logger = logging.getLogger(__name__)

Resolver = Callable[[str, int], Awaitable[list[str]]]

MAX_HEADER_BYTES = 64 * 1024
CONNECT_TIMEOUT_S = 15.0
IDLE_TIMEOUT_S = 300.0
MAX_CONNECTIONS = 512


async def system_resolver(host: str, port: int) -> list[str]:
    loop = asyncio.get_running_loop()
    infos = await asyncio.wait_for(loop.getaddrinfo(host, port, type=socket.SOCK_STREAM), 5.0)
    out: list[str] = []
    for info in infos:
        addr = info[4][0].split("%")[0]
        if addr not in out:
            out.append(addr)
    return out


@dataclass
class EgressDecision:
    allowed: bool
    reason: str
    address: Optional[str] = None      # the pinned IP to connect to


@dataclass
class EgressProxy:
    resolver: Resolver = system_resolver
    listen_host: str = "127.0.0.1"
    port: int = 0
    permanent: set = field(default_factory=set)          # {(host, port)} from the user's saved allowlist
    _grants: dict = field(default_factory=dict)          # (host, port) -> set(grant ids)
    blocked_log: list = field(default_factory=list)      # recent refusals (for monitoring/tests)
    _server: Optional[asyncio.AbstractServer] = None
    _active: int = 0

    # ── grants ────────────────────────────────────────────────────────────────
    def grant(self, host: str, port: int, grant_id: str) -> None:
        self._grants.setdefault((normalize_host(host), int(port)), set()).add(grant_id)

    def revoke(self, grant_id: str) -> None:
        for key in list(self._grants):
            self._grants[key].discard(grant_id)
            if not self._grants[key]:
                del self._grants[key]

    def set_permanent(self, entries: Iterable[tuple[str, int]]) -> None:
        self.permanent = {(normalize_host(h), int(p)) for h, p in entries}

    def _granted(self, host: str, port: int) -> bool:
        key = (normalize_host(host), int(port))
        return key in self._grants or key in self.permanent

    # ── policy ────────────────────────────────────────────────────────────────
    async def decide(self, host: str, port: int) -> EgressDecision:
        host = normalize_host(host)
        if not host or not (0 < port < 65536):
            return EgressDecision(False, "invalid destination")
        if host in _METADATA_HOSTS:
            return EgressDecision(False, f"{host} is a cloud metadata endpoint")
        literal = _as_ip(host)
        if literal is not None:
            addresses = [str(literal)]
        else:
            if host == "localhost" or host.endswith(".localhost"):
                addresses = ["127.0.0.1"]
            else:
                try:
                    addresses = await self.resolver(host, port)
                except Exception as exc:
                    return EgressDecision(False, f"could not resolve {host} ({type(exc).__name__})")
                if not addresses:
                    return EgressDecision(False, f"{host} has no address")
        private = False
        for addr in addresses:
            ip = _as_ip(addr)
            if ip is None:
                return EgressDecision(False, f"{host} resolved to an unusable address")
            level = _ip_level(ip)
            if level == NetLevel.BLOCK:
                return EgressDecision(False, f"{host} resolves to a metadata/link-local/reserved address ({ip})")
            if level == NetLevel.CONFIRM:
                private = True
        if private and not self._granted(host, port):
            return EgressDecision(False, f"{host}:{port} is on the local/private network and was not authorized")
        # Pin: connect to exactly the first address we validated.
        return EgressDecision(True, "allowed", addresses[0])

    # ── server ────────────────────────────────────────────────────────────────
    async def start(self) -> int:
        self._server = await asyncio.start_server(self._handle, self.listen_host, self.port, limit=MAX_HEADER_BYTES)
        self.port = self._server.sockets[0].getsockname()[1]
        return self.port

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            try:
                await asyncio.wait_for(self._server.wait_closed(), 2)
            except Exception:
                pass
            self._server = None

    @property
    def server_arg(self) -> str:
        return f"http://{self.listen_host}:{self.port}"

    def _refuse_log(self, host: str, port: int, reason: str) -> None:
        self.blocked_log.append((host, port, reason))
        del self.blocked_log[:-200]
        logger.warning("Egress refused %s:%s — %s", host, port, reason)

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        if self._active >= MAX_CONNECTIONS:
            writer.close()
            return
        self._active += 1
        try:
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 30)
            lines = head.decode("latin-1").split("\r\n")
            method, target, version = (lines[0].split(" ") + ["", "", ""])[:3]
            if method.upper() == "CONNECT":
                host, _, port_s = target.rpartition(":")
                await self._tunnel(reader, writer, host, int(port_s or 443))
            else:
                await self._forward(reader, writer, method, target, version, lines[1:])
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, asyncio.TimeoutError, ValueError, ConnectionError):
            pass
        except Exception:
            logger.exception("Egress proxy error")
        finally:
            self._active -= 1
            try:
                writer.close()
            except Exception:
                pass

    async def _deny(self, writer, host: str, port: int, reason: str) -> None:
        self._refuse_log(host, port, reason)
        body = (f"<!doctype html><title>Blocked by Direct Act</title><h1>Blocked by Direct Act</h1>"
                f"<p>{_html(reason)}.</p><p>If you need this address, ask for it explicitly in your instruction "
                "or add it in Browser → Private network access.</p>").encode()
        writer.write(b"HTTP/1.1 403 Forbidden\r\nContent-Type: text/html; charset=utf-8\r\n"
                     b"X-Direct-Act-Blocked: 1\r\nConnection: close\r\nContent-Length: "
                     + str(len(body)).encode() + b"\r\n\r\n" + body)
        await writer.drain()

    async def _open(self, address: str, port: int):
        return await asyncio.wait_for(asyncio.open_connection(address, port), CONNECT_TIMEOUT_S)

    async def _tunnel(self, reader, writer, host: str, port: int) -> None:
        host = host.strip("[]")
        decision = await self.decide(host, port)
        if not decision.allowed:
            await self._deny(writer, host, port, decision.reason)
            return
        try:
            up_r, up_w = await self._open(decision.address, port)
        except Exception as exc:
            writer.write(b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\nContent-Length: 0\r\n\r\n")
            await writer.drain()
            logger.debug("Upstream connect failed for %s: %s", host, exc)
            return
        writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
        await writer.drain()
        await _pipe_both(reader, writer, up_r, up_w)

    async def _forward(self, reader, writer, method, target, version, header_lines) -> None:
        from urllib.parse import urlsplit
        try:
            parts = urlsplit(target)
        except ValueError:
            await self._deny(writer, "?", 0, "malformed request")
            return
        if parts.scheme.lower() not in ("http", "ws") or not parts.hostname:
            await self._deny(writer, parts.hostname or "?", 0, "only proxied http requests are accepted")
            return
        host = parts.hostname
        port = parts.port or 80
        decision = await self.decide(host, port)
        if not decision.allowed:
            await self._deny(writer, host, port, decision.reason)
            return
        try:
            up_r, up_w = await self._open(decision.address, port)
        except Exception:
            writer.write(b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\nContent-Length: 0\r\n\r\n")
            await writer.drain()
            return
        path = parts.path or "/"
        if parts.query:
            path += "?" + parts.query
        kept = [h for h in header_lines if h and not h.lower().startswith(("proxy-", "connection:", "keep-alive:"))]
        upgrade = any(h.lower().startswith("upgrade:") for h in kept)
        conn_hdr = "Connection: Upgrade" if upgrade else "Connection: close"
        up_w.write(f"{method} {path} {version}\r\n".encode("latin-1") +
                   ("\r\n".join(kept + [conn_hdr]) + "\r\n\r\n").encode("latin-1"))
        await up_w.drain()
        await _pipe_both(reader, writer, up_r, up_w)


def _html(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


async def _pipe(src: asyncio.StreamReader, dst: asyncio.StreamWriter) -> None:
    try:
        while True:
            data = await asyncio.wait_for(src.read(65536), IDLE_TIMEOUT_S)
            if not data:
                break
            dst.write(data)
            await dst.drain()
    except Exception:
        pass
    finally:
        try:
            dst.close()
        except Exception:
            pass


async def _pipe_both(r1, w1, r2, w2) -> None:
    await asyncio.gather(_pipe(r1, w2), _pipe(r2, w1))


def grants_for_hosts(hosts_and_ports: Iterable[tuple[str, Optional[int]]]) -> list[tuple[str, int]]:
    """Narrow host:port grants; a host without an explicit port gets 80 and 443 only."""
    out: list[tuple[str, int]] = []
    for host, port in hosts_and_ports:
        h = normalize_host(host)
        if not h:
            continue
        for p in ([port] if port else [80, 443]):
            out.append((h, int(p)))
    return out


# Registry: browser context → its proxy (so the agent can add task-scoped grants).
_REGISTRY: dict[int, EgressProxy] = {}


def register(context, proxy: EgressProxy) -> None:
    _REGISTRY[id(context)] = proxy


def unregister(context) -> None:
    _REGISTRY.pop(id(context), None)


def proxy_for(context) -> Optional[EgressProxy]:
    return _REGISTRY.get(id(context))
