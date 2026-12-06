"""Network destination policy for the browser agent (SSRF / internal-network guard).

The agent drives a real browser on the user's machine, so a prompt-injected page
could try to send it to the router admin page, a local service or a cloud
metadata endpoint. Rules (deterministic, never decided by the model):

  BLOCK    cloud-metadata / link-local / unspecified / multicast / reserved
           addresses — never visited, even with approval.
  CONFIRM  loopback, private (RFC 1918), CGNAT, IPv6 ULA and local-only names
           (localhost, *.local, *.internal, single-label hosts …) — allowed
           without asking only when the user's own instruction names that host;
           otherwise the user must approve.
  ALLOW    everything else.

Hostnames are also resolved (when an event loop is available) so a public-looking
name that points to an internal address is treated as internal. Browsers resolve
again at connection time, so DNS rebinding remains a documented residual risk.
"""
from __future__ import annotations

import asyncio
import ipaddress
import re
import socket
from dataclasses import dataclass
from enum import Enum
from typing import Iterable, Optional
from urllib.parse import urlsplit


class NetLevel(str, Enum):
    ALLOW = "allow"
    CONFIRM = "confirm"
    BLOCK = "block"


@dataclass(frozen=True)
class NetDecision:
    level: NetLevel
    reason: str
    host: str = ""


_METADATA_HOSTS = {
    "metadata", "metadata.google.internal", "metadata.goog", "instance-data", "instance-data.ec2.internal",
    "metadata.azure.com", "169.254.169.254", "fd00:ec2::254", "100.100.100.200",
}
_LOCAL_SUFFIXES = (".localhost", ".local", ".internal", ".lan", ".home", ".home.arpa", ".intranet", ".corp",
                   ".private", ".localdomain")
_CGNAT = ipaddress.ip_network("100.64.0.0/10")


def normalize_host(host: str) -> str:
    h = (host or "").strip().lower().rstrip(".")
    if h.startswith("[") and h.endswith("]"):
        h = h[1:-1]
    return h


def _as_ip(host: str) -> Optional[ipaddress._BaseAddress]:
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        # Browsers accept legacy IPv4 forms (decimal, octal, hex, shorthand): 2130706433, 0x7f.1, 127.1
        if re.fullmatch(r"[0-9a-fx.]+", host) and re.search(r"\d", host):
            try:
                ip = ipaddress.ip_address(socket.inet_aton(host))
            except OSError:
                return None
        else:
            return None
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        return ip.ipv4_mapped
    return ip


def _ip_level(ip) -> Optional[NetLevel]:
    if str(ip) in _METADATA_HOSTS:
        return NetLevel.BLOCK
    if ip.is_link_local or ip.is_unspecified or ip.is_multicast:
        return NetLevel.BLOCK
    if ip.is_loopback or ip.is_private or (isinstance(ip, ipaddress.IPv4Address) and ip in _CGNAT):
        return NetLevel.CONFIRM
    if ip.is_reserved:
        return NetLevel.BLOCK
    return None


def hosts_in_text(text: str) -> set[str]:
    """Hosts the user named themselves (URLs, bare domains, IPs, localhost[:port])."""
    found: set[str] = set()
    for m in re.finditer(r"\b[a-z][a-z0-9+.-]*://[^\s<>\"']+", text or "", re.I):
        try:
            found.add(normalize_host(urlsplit(m.group(0)).hostname or ""))
        except ValueError:
            pass
    for m in re.finditer(r"(?<![\w@/.-])((?:[a-z0-9-]+\.)+[a-z]{2,}|localhost|\d{1,3}(?:\.\d{1,3}){3})(?::\d+)?\b",
                         text or "", re.I):
        found.add(normalize_host(m.group(1)))
    return {h for h in found if h}


def classify_url(url: str, intended_hosts: Iterable[str] = ()) -> NetDecision:
    """Static (no DNS) classification of a destination URL."""
    try:
        parts = urlsplit((url or "").strip())
    except ValueError:
        return NetDecision(NetLevel.BLOCK, "Malformed URL")
    if parts.scheme.lower() not in ("http", "https"):
        return NetDecision(NetLevel.ALLOW, "non-network scheme (judged by the scheme policy)")
    host = normalize_host(parts.hostname or "")
    if not host:
        return NetDecision(NetLevel.BLOCK, "URL has no host")
    intended = {normalize_host(h) for h in intended_hosts}
    if host in _METADATA_HOSTS:
        return NetDecision(NetLevel.BLOCK, f"{host} is a cloud metadata endpoint", host)
    ip = _as_ip(host)
    level = _ip_level(ip) if ip is not None else None
    if level is None and ip is None:
        if host == "localhost" or host.endswith(_LOCAL_SUFFIXES) or "." not in host:
            level = NetLevel.CONFIRM
    if level == NetLevel.BLOCK:
        return NetDecision(NetLevel.BLOCK, f"{host} is a link-local, metadata or reserved address", host)
    if level == NetLevel.CONFIRM:
        if host in intended or (ip is not None and str(ip) in intended):
            return NetDecision(NetLevel.ALLOW, f"{host} is internal but was named in your request", host)
        return NetDecision(NetLevel.CONFIRM, f"{host} is on your local or private network", host)
    return NetDecision(NetLevel.ALLOW, "public destination", host)


async def classify_url_resolved(url: str, intended_hosts: Iterable[str] = (), timeout: float = 2.0) -> NetDecision:
    """Static classification plus DNS: a public name resolving to an internal address is internal."""
    static = classify_url(url, intended_hosts)
    if static.level != NetLevel.ALLOW or not static.host or _as_ip(static.host) is not None \
            or static.reason.endswith("named in your request"):
        return static
    try:
        loop = asyncio.get_running_loop()
        infos = await asyncio.wait_for(loop.getaddrinfo(static.host, None, proto=socket.IPPROTO_TCP), timeout)
    except Exception:
        return static        # unresolvable here: the browser will fail the same way
    worst: Optional[NetLevel] = None
    for info in infos:
        ip = _as_ip(info[4][0].split("%")[0])
        lvl = _ip_level(ip) if ip is not None else None
        if lvl == NetLevel.BLOCK:
            return NetDecision(NetLevel.BLOCK, f"{static.host} resolves to a link-local/metadata address", static.host)
        if lvl == NetLevel.CONFIRM:
            worst = lvl
    if worst == NetLevel.CONFIRM:
        intended = {normalize_host(h) for h in intended_hosts}
        if static.host in intended:
            return NetDecision(NetLevel.ALLOW, f"{static.host} is internal but was named in your request", static.host)
        return NetDecision(NetLevel.CONFIRM, f"{static.host} resolves to an address on your private network", static.host)
    return static
