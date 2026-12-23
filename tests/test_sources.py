"""Network-free tests of the source chooser and redirects."""

import socket
import time

import pytest

from mlcourse import sources
from mlcourse.courseware import UNITS


def test_reading_inventory():
    assert set(sources.READINGS["lessons"]) == set(UNITS)
    for key, entry in sources.REFERENCES.items():
        assert entry["section"].strip(), key
        assert entry["url"] != entry["general"], key
        if key in UNITS:
            assert entry["document"].strip(), key
        for field in ("url", "general"):
            url = sources.urlsplit(entry[field])
            assert url.scheme == "https" and url.hostname and not url.username, key


@pytest.mark.parametrize(
    "codes,action",
    [
        ([200], "exact"),
        ([404], "general"),
        ([410], "general"),
        ([403, 200], "exact"),
        ([405, 200], "exact"),
        ([403, 403], "choose"),
        ([429], "choose"),
        ([503], "choose"),
        ([301, 302, 200], "exact"),
        ([301] * 6, "choose"),
    ],
)
def test_source_resolution(monkeypatch, codes, action):
    methods = []
    remaining = iter(codes)

    def send(parts, method, timeout):
        methods.append(method)
        return next(remaining), "/another"

    monkeypatch.setattr(sources, "_send", send)
    assert sources.resolve("01.01") == action
    assert len(methods) == len(codes)
    if codes[0] in (403, 405):
        assert methods == ["HEAD", "GET"]


def test_only_catalog_hosts(monkeypatch):
    for key in ["https://localhost/", None, {}, "missing"]:
        with pytest.raises(ValueError):
            sources.resolve(key)
    calls = []

    def redirect(parts, *args):
        calls.append(parts.hostname)
        return 301, "https://127.0.0.1/"

    monkeypatch.setattr(sources, "_send", redirect)
    assert sources.resolve("01.01") == "choose" and len(calls) == 1
    for address in ("127.0.0.1", "::1", "192.168.10.2", "169.254.169.254", "0.0.0.0"):
        monkeypatch.setattr(
            socket, "getaddrinfo", lambda *a, **kw: [(socket.AF_INET, 1, 6, "", (address, 443))]
        )
        with pytest.raises(ValueError):
            sources._public_address("invalid.example")


def test_global_deadline_and_failure(monkeypatch):
    def delayed(*args):
        time.sleep(0.25)
        return 200, None

    monkeypatch.setattr(sources, "_send", delayed)
    start = time.monotonic()
    assert sources.resolve("01.01", budget=0.04) == "choose"
    assert time.monotonic() - start < 0.2

    def failed(*args):
        raise socket.gaierror()

    monkeypatch.setattr(sources, "_send", failed)
    assert sources.resolve("01.01") == "choose"


def test_click_only_uses_bundled_key_without_progress(tmp_path, monkeypatch):
    from mlcourse.server import Service

    calls = []

    def sent(parts, method, timeout):
        calls.append((parts.geturl(), method))
        return 410, None

    monkeypatch.setattr(sources, "_send", sent)
    service = Service(tmp_path)
    try:
        catalog = service.api("course", {})["references"]
        assert not calls and not service.store.progress()
        with pytest.raises(ValueError):
            service.api("resolve_link", {"key": "https://invalid.example/"})
        assert service.api("resolve_link", {"key": "01.01", "url": "https://invalid.example/"}) == {
            "action": "general"
        }
        assert calls == [(catalog["01.01"]["url"], "HEAD")]
        assert not service.store.progress()
    finally:
        service.jobs.close()


def test_sender_omits_fragment_and_local_state(monkeypatch):
    from unittest.mock import MagicMock

    connection = MagicMock()
    result = connection.return_value.getresponse.return_value.__enter__.return_value
    result.status = 200
    result.getheader.return_value = None
    monkeypatch.setattr(sources, "_Connection", connection)
    parts = sources.urlsplit("https://example.org/doc?q=4#page=5")
    assert sources._send(parts, "GET", 0.1) == (200, None)
    connection.return_value.request.assert_called_once_with(
        "GET", "/doc?q=4", headers={"Connection": "close"}
    )
    connection.return_value.close.assert_called_once()


def test_vetted_connection_preserves_tls_name(monkeypatch):
    from unittest.mock import MagicMock

    address = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))
    lookup = MagicMock(return_value=[address])
    sock, tls = MagicMock(), MagicMock()
    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    monkeypatch.setattr(socket, "socket", sock)
    client = sources._Connection("example.org", timeout=0.1, context=tls)
    client.connect()
    lookup.assert_called_once()
    sock.return_value.connect.assert_called_once_with(address[4])
    tls.wrap_socket.assert_called_once_with(sock.return_value, server_hostname="example.org")
    tls.wrap_socket.side_effect = sources.ssl.SSLCertVerificationError()
    with pytest.raises(sources.ssl.SSLCertVerificationError):
        client.connect()
    sock.return_value.close.assert_called_once()


def test_busy_resolver_returns_choices(monkeypatch):
    import threading

    monkeypatch.setattr(sources, "_slots", threading.BoundedSemaphore(0))
    monkeypatch.setattr(sources, "_send", lambda *args: pytest.fail("No network slots available"))
    assert sources.resolve("01.01") == "choose"
