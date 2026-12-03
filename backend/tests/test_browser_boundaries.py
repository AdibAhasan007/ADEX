"""Browser extraction boundaries use controlled DNS and in-memory HTTP streams."""

import asyncio
import socket

import pytest

from adix.specialists import browser_agent as module
from adix.specialists.browser_agent import BrowserAgent


@pytest.mark.parametrize("url", [
    "http://172.16.0.1/", "http://169.254.169.254/", "http://100.64.0.1/",
    "http://[::ffff:127.0.0.1]/", "http://[fe80::1]/", "http://[fc00::1]/",
    "http://224.0.0.1/", "http://user:secret@example.com/", "http://example.com:8765/",
    "http://localhost./", "http://printer/", "https://example.com\r\n/", "http://example.com:0/",
    "http://[2002:7f00:1::]/", "http://[64:ff9b::7f00:1]/",
])
def test_internal_and_ambiguous_urls_are_rejected(url):
    assert BrowserAgent.is_safe_url(url) is False


class Writer:
    def __init__(self):
        self.closed = False
        self.data = b""

    def write(self, data):
        self.data += data

    async def drain(self):
        pass

    def close(self):
        self.closed = True

    async def wait_closed(self):
        pass


def response(body, status="200 OK", headers="Content-Type: text/html; charset=utf-8\r\n"):
    encoded = body.encode()
    return f"HTTP/1.1 {status}\r\n{headers}Content-Length: {len(encoded)}\r\n\r\n".encode() + encoded


def fake_network(monkeypatch, replies, *, addresses=None):
    calls, writers = [], []

    async def resolve(host, port, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, port)) for address in (addresses or ["93.184.216.34"])]

    async def connect(host, port, **kwargs):
        calls.append((host, port, kwargs))
        reader = asyncio.StreamReader()
        reader.feed_data(replies[len(calls) - 1])
        reader.feed_eof()
        writer = Writer()
        writers.append(writer)
        return reader, writer

    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", resolve)
    monkeypatch.setattr(asyncio, "open_connection", connect)
    return calls, writers


@pytest.mark.anyio
async def test_socket_is_pinned_and_tls_uses_original_hostname(monkeypatch):
    calls, writers = fake_network(monkeypatch, [response('<title>Careers</title><h1>Python Engineer</h1><script>secret()</script><iframe src="http://127.0.0.1"></iframe><p>Apply here</p>')])
    result = await BrowserAgent.extract_page_content("https://jobs.example.com/careers")
    assert result["success"] is True
    assert result["title"] == "Careers"
    assert "Python Engineer" in result["headings"]
    assert "secret()" not in result["text_snippet"]
    assert len(calls) == 1
    assert calls[0][0] == "93.184.216.34"
    assert calls[0][2]["server_hostname"] == "jobs.example.com"
    assert b"Host: jobs.example.com" in writers[0].data
    assert writers[0].closed


@pytest.mark.anyio
async def test_dns_mixed_public_private_fails_before_connect(monkeypatch):
    calls, _ = fake_network(monkeypatch, [], addresses=["93.184.216.34", "127.0.0.1"])
    result = await BrowserAgent.extract_page_content("https://jobs.example.com")
    assert result["success"] is False
    assert calls == []


@pytest.mark.anyio
async def test_redirect_to_internal_target_is_blocked_and_closed(monkeypatch):
    calls, writers = fake_network(monkeypatch, [response("", "302 Found", "Location: http://169.254.169.254/latest\r\n")])
    result = await BrowserAgent.extract_page_content("https://jobs.example.com")
    assert result["success"] is False
    assert len(calls) == 1
    assert writers[0].closed


@pytest.mark.anyio
@pytest.mark.parametrize("reply", [
    b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: 3000000\r\n\r\n",
    response("compressed", headers="Content-Type: text/html\r\nContent-Encoding: gzip\r\n"),
    response("{\"data\":1}", headers="Content-Type: application/json\r\n"),
    b"HTTP/1.1 200 OK\r\nContent-Length: 9\r\n\r\nx",
])
async def test_unsafe_or_incomplete_response_fails_and_closes(monkeypatch, reply):
    _, writers = fake_network(monkeypatch, [reply])
    result = await BrowserAgent.extract_page_content("https://jobs.example.com")
    assert result["success"] is False
    assert writers[0].closed


@pytest.mark.anyio
async def test_cancellation_closes_network_transport(monkeypatch):
    calls, writers = fake_network(monkeypatch, [b""])
    original = asyncio.open_connection
    opened = asyncio.Event()

    async def pending(*args, **kwargs):
        _, writer = await original(*args, **kwargs)
        opened.set()
        return asyncio.StreamReader(), writer

    monkeypatch.setattr(asyncio, "open_connection", pending)
    operation = asyncio.create_task(BrowserAgent.extract_page_content("https://jobs.example.com"))
    await asyncio.wait_for(opened.wait(), 2)
    operation.cancel()
    with pytest.raises(asyncio.CancelledError):
        await operation
    assert calls
    assert writers[0].closed


@pytest.mark.anyio
async def test_public_redirect_revalidates_and_pins_each_connection(monkeypatch):
    calls, writers = fake_network(monkeypatch, [
        response("", "302 Found", "Location: https://other.example.com/job\r\n"),
        response("<p>Public job fixture</p>"),
    ])
    result = await BrowserAgent.extract_page_content("https://jobs.example.com")
    assert result["success"]
    assert result["url"] == "https://other.example.com/job"
    assert [call[2]["server_hostname"] for call in calls] == ["jobs.example.com", "other.example.com"]
    assert all(writer.closed for writer in writers)


@pytest.mark.anyio
async def test_chunked_page_is_parsed_without_browser_subresources(monkeypatch):
    body = b"<h2>Python jobs</h2>"
    chunked = b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nTransfer-Encoding: chunked\r\n\r\n" + f"{len(body):x}\r\n".encode() + body + b"\r\n0\r\n\r\n"
    calls, writers = fake_network(monkeypatch, [chunked])
    result = await BrowserAgent.extract_page_content("https://jobs.example.com")
    assert result["success"]
    assert result["headings"] == ["Python jobs"]
    assert len(calls) == 1 and writers[0].closed


@pytest.mark.anyio
async def test_redirect_loop_is_bounded(monkeypatch):
    calls, writers = fake_network(monkeypatch, [response("", "302 Found", "Location: /loop\r\n")] * 4)
    result = await BrowserAgent.extract_page_content("https://jobs.example.com")
    assert not result["success"]
    assert "redirect limit" in result["error"]
    assert len(calls) == 4 and all(writer.closed for writer in writers)


@pytest.mark.anyio
async def test_incomplete_stream_times_out_and_closes(monkeypatch):
    _, writers = fake_network(monkeypatch, [b""])
    original = asyncio.open_connection

    async def pending(*args, **kwargs):
        _, writer = await original(*args, **kwargs)
        return asyncio.StreamReader(), writer

    monkeypatch.setattr(asyncio, "open_connection", pending)
    result = await BrowserAgent.extract_page_content("https://jobs.example.com", timeout_sec=0.1)
    assert not result["success"]
    assert writers[0].closed


def test_dns_guard_rejects_transition_addresses():
    assert not module._public_address("2002:7f00:1::")
    assert not module._public_address("64:ff9b::7f00:1")
