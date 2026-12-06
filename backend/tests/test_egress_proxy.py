"""SEC-22 egress proxy: network-boundary enforcement with DNS pinning (no real external hosts).

A local HTTP server plays the "internal service"; a mock resolver plays DNS, including a
rebinding resolver that answers public first and loopback afterwards.
"""
import asyncio
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.services.browser.egress_proxy import EgressProxy, grants_for_hosts


class _H(BaseHTTPRequestHandler):
    def do_GET(self):
        body = f"internal secret for {self.headers.get('Host')}".encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def internal():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_port
    srv.shutdown()


def resolver_of(table):
    async def resolve(host, port):
        v = table[host]
        return v() if callable(v) else list(v)
    return resolve


async def _get(proxy, url):
    r, w = await asyncio.open_connection("127.0.0.1", proxy.port)
    w.write(f"GET {url} HTTP/1.1\r\nHost: x\r\n\r\n".encode())
    await w.drain()
    data = await asyncio.wait_for(r.read(), 5)
    w.close()
    return data.decode("latin-1")


async def _connect(proxy, target):
    r, w = await asyncio.open_connection("127.0.0.1", proxy.port)
    w.write(f"CONNECT {target} HTTP/1.1\r\nHost: {target}\r\n\r\n".encode())
    await w.drain()
    line = (await asyncio.wait_for(r.readline(), 5)).decode()
    w.close()
    return line


@pytest.mark.parametrize("host", ["169.254.169.254", "metadata.google.internal", "100.100.100.200",
                                  "fd00:ec2::254", "::ffff:169.254.169.254", "0.0.0.0", "224.0.0.1",
                                  "240.0.0.1", "fe80::1", "2002:7f00:1::1", "192.0.2.10", "198.18.0.1", "0.1.2.3"])
async def test_metadata_link_local_reserved_never_allowed_even_with_grant(host):
    p = EgressProxy(resolver=resolver_of({}))
    p.grant(host, 80, "t")
    p.set_permanent([(host, 80)])
    d = await p.decide(host, 80)
    assert not d.allowed, (host, d)


@pytest.mark.parametrize("host", ["127.0.0.1", "10.0.0.5", "192.168.1.1", "172.16.4.4", "::1", "localhost",
                                  "app.localhost", "::ffff:127.0.0.1", "100.64.0.1"])
async def test_private_needs_host_and_port_scoped_grant(host):
    p = EgressProxy(resolver=resolver_of({}))
    assert not (await p.decide(host, 8080)).allowed
    p.grant(host, 8080, "task:1")
    assert (await p.decide(host, 8080)).allowed
    assert not (await p.decide(host, 8081)).allowed          # other port on the same host stays blocked
    p.revoke("task:1")
    assert not (await p.decide(host, 8080)).allowed          # grant ends with the task


async def test_public_name_resolving_to_private_is_blocked_and_any_bad_answer_blocks():
    p = EgressProxy(resolver=resolver_of({"evil.test": ["127.0.0.1"], "mixed.test": ["93.184.216.34", "10.1.1.1"],
                                          "meta.test": ["93.184.216.34", "169.254.169.254"],
                                          "ok.test": ["93.184.216.34"]}))
    assert not (await p.decide("evil.test", 80)).allowed
    assert not (await p.decide("mixed.test", 80)).allowed
    assert not (await p.decide("meta.test", 443)).allowed
    d = await p.decide("ok.test", 443)
    assert d.allowed and d.address == "93.184.216.34"


async def test_dns_rebinding_is_blocked_at_connection_time(internal):
    answers = iter([["93.184.216.34"], ["127.0.0.1"], ["127.0.0.1"]])
    p = EgressProxy(resolver=resolver_of({"rebind.test": lambda: next(answers)}))
    first = await p.decide("rebind.test", internal)
    assert first.allowed and first.address == "93.184.216.34"      # pinned to the validated public address
    await p.start()
    try:
        out = await _get(p, f"http://rebind.test:{internal}/")      # second lookup now says 127.0.0.1
        assert out.startswith("HTTP/1.1 403") and "internal secret" not in out and "X-Direct-Act-Blocked" in out
        line = await _connect(p, f"rebind.test:{internal}")
        assert line.startswith("HTTP/1.1 403")
    finally:
        await p.stop()


async def test_proxy_forwards_only_after_grant_and_to_pinned_address(internal):
    p = EgressProxy(resolver=resolver_of({"nas.test": ["127.0.0.1"]}))
    await p.start()
    try:
        assert (await _get(p, f"http://nas.test:{internal}/")).startswith("HTTP/1.1 403")
        assert (await _get(p, f"http://127.0.0.1:{internal}/")).startswith("HTTP/1.1 403")
        p.grant("nas.test", internal, "task:1")
        ok = await _get(p, f"http://nas.test:{internal}/")
        assert ok.startswith("HTTP/1.0 200") or ok.startswith("HTTP/1.1 200")
        assert "internal secret" in ok
        assert (await _get(p, f"http://127.0.0.1:{internal}/")).startswith("HTTP/1.1 403")   # literal IP needs its own grant
        assert (await _connect(p, f"nas.test:{internal}")).startswith("HTTP/1.1 200")
    finally:
        await p.stop()


async def test_non_http_and_malformed_requests_are_refused():
    p = EgressProxy(resolver=resolver_of({}))
    await p.start()
    try:
        assert (await _get(p, "ftp://127.0.0.1/")).startswith("HTTP/1.1 403")
        assert (await _get(p, "/relative/path")).startswith("HTTP/1.1 403")
        assert (await _get(p, "file:///etc/passwd")).startswith("HTTP/1.1 403")
    finally:
        await p.stop()


async def test_unresolvable_host_is_refused():
    async def fail(host, port):
        raise OSError("nxdomain")
    p = EgressProxy(resolver=fail)
    assert not (await p.decide("nowhere.test", 443)).allowed


def test_grants_from_user_text_default_ports():
    assert sorted(grants_for_hosts([("nas.local", None), ("10.0.0.2", 8443)])) == [
        ("10.0.0.2", 8443), ("nas.local", 80), ("nas.local", 443)]
