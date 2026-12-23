"""Resolve only bundled reading references, after a student's explicit click."""

from __future__ import annotations

import http.client
import ipaddress
import json
import socket
import ssl
import threading
import time
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from .courseware import SOURCES

READINGS = json.loads((Path(__file__).parent / "course" / "references.json").read_text("utf8"))


def _fallback(item):
    url = item["url"]
    host = urlsplit(url).hostname
    default = READINGS["general"][host]
    if url != default:
        return default
    if host == "github.com":
        return url + "/blob/master/README.rst"
    return url.rsplit("/", 1)[0] + "/"


REFERENCES = {
    **READINGS["lessons"],
    **{
        key: dict(url=item["url"], section=item["title"], general=_fallback(item))
        for key, item in SOURCES.items()
    },
}
HOSTS = {urlsplit(item["url"]).hostname for item in REFERENCES.values()} | {
    "archive.ics.uci.edu",
    "www.archive.ics.uci.edu",
    "education.yandex.ru",
    "d2l.ai",
}
_slots = threading.BoundedSemaphore(4)


def _public_address(host):
    addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    for _, _, _, _, addr in addresses:
        ip = ipaddress.ip_address(addr[0])
        if not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback:
            raise ValueError("Non-public destination")
    return next((a for a in addresses if a[0] == socket.AF_INET), addresses[0])


class _Connection(http.client.HTTPSConnection):
    """Connect to the vetted address, retaining the hostname for TLS and Host."""

    def connect(self):
        family, kind, proto, _, addr = _public_address(self.host)
        raw = socket.socket(family, kind, proto)
        try:
            raw.settimeout(self.timeout)
            raw.connect(addr)
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except BaseException:
            raw.close()
            raise


def _send(parts, method, timeout):
    client = _Connection(parts.hostname, timeout=timeout, context=ssl.create_default_context())
    try:
        path = (parts.path or "/") + ("?" + parts.query if parts.query else "")
        client.request(method, path, headers={"Connection": "close"})
        with client.getresponse() as r:
            return r.status, r.getheader("Location")
    finally:
        client.close()


def _probe(url, deadline):
    method = "HEAD"
    for _ in range(6):
        parts = urlsplit(url)
        remaining = deadline - time.monotonic()
        if (
            remaining <= 0
            or parts.scheme != "https"
            or parts.hostname not in HOSTS
            or parts.username is not None
            or parts.port not in (443, None)
        ):
            return "choose"
        status, location = _send(parts, method, remaining)
        if time.monotonic() >= deadline:
            return "choose"
        if 200 <= status < 300:
            return "exact"
        if status in (301, 302, 303, 307, 308) and location:
            url = urljoin(url, location)
            continue
        if status in (403, 405, 501) and method == "HEAD":
            method = "GET"
            continue
        if status in (404, 410):
            return "general"
        return "choose"
    return "choose"


def resolve(key, budget=0.94):
    """Bound even DNS and stalled TLS. Never pass a browser-supplied URL."""
    if not isinstance(key, str) or key not in REFERENCES:
        raise ValueError("Неизвестный источник")
    if not _slots.acquire(blocking=False):
        return "choose"
    deadline = time.monotonic() + budget
    ready = threading.Event()
    outcome = "choose"

    def worker():
        nonlocal outcome
        try:
            outcome = _probe(REFERENCES[key]["url"], deadline)
        except (OSError, ValueError, IndexError, http.client.HTTPException):
            pass
        finally:
            _slots.release()
            ready.set()

    threading.Thread(target=worker, daemon=True).start()
    if ready.wait(max(0, deadline - time.monotonic())) and time.monotonic() < deadline:
        return outcome
    return "choose"
