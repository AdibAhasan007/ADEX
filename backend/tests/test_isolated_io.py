"""Verify the isolated test runner without ever reaching a network/native sink."""

import os
import sys
from unittest.mock import Mock
import urllib.request

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("ADIX_ISOLATED_TESTS") != "1",
    reason="Run through scripts/test-backend-isolated.py to test its process-wide guards.",
)


@pytest.fixture
def network_sink(monkeypatch):
    # Even the RED run is safe: this lower boundary stops all real urllib sockets.
    sink = Mock(side_effect=AssertionError("Unprotected urllib transport reached"))
    monkeypatch.setattr(urllib.request.AbstractHTTPHandler, "do_open", sink)
    return sink


@pytest.mark.parametrize("scheme", ["http", "https"])
@pytest.mark.parametrize("entry", ["urlopen", "opener"])
def test_isolated_runner_blocks_urllib_before_transport(network_sink, scheme, entry):
    request = urllib.request.Request(f"{scheme}://unit-test.invalid/guard")
    call = urllib.request.urlopen if entry == "urlopen" else urllib.request.build_opener().open
    with pytest.raises(RuntimeError, match="External I/O is disabled"):
        call(request, timeout=1)
    network_sink.assert_not_called()


@pytest.mark.anyio
async def test_isolated_runner_blocks_google_tts_before_transport(monkeypatch):
    import httpcore
    import time
    from adix.speech.google_tts import GoogleTTSClient, GoogleTTSError
    sink = Mock(side_effect=AssertionError("Unprotected Google transport reached"))
    monkeypatch.setattr(httpcore.AsyncConnectionPool, "handle_async_request", sink)
    credentials = Mock()
    credentials.get_credential.return_value = "public-fixture-key"
    with pytest.raises(GoogleTTSError):
        await GoogleTTSClient(credentials).synthesize("Public test sentence.", "en", "male",
                                                     "gemini-3.8-flash-lite-tts", deadline=time.monotonic() + 1)
    sink.assert_not_called()


@pytest.mark.anyio
async def test_isolated_runner_blocks_secondary_sdk_http_before_transport(monkeypatch):
    import httpx2
    sink = Mock(side_effect=AssertionError("Unprotected secondary transport reached"))
    transport = httpx2.AsyncHTTPTransport()
    monkeypatch.setattr(transport._pool, "handle_async_request", sink)
    try:
        with pytest.raises(RuntimeError, match="External I/O is disabled"):
            await transport.handle_async_request(httpx2.Request("GET", "https://unit-test.invalid/guard"))
        sink.assert_not_called()
    finally:
        await transport.aclose()


@pytest.mark.skipif(os.name != "nt", reason="Windows shell boundary")
def test_isolated_runner_blocks_shell_open_before_native_action():
    sentinel = r"C:\adix-isolation-fixture-never-open.txt"
    attempts = []

    def audit(event, args):
        if event.startswith("os.startfile") and args[0] == sentinel:
            attempts.append(event)
            raise AssertionError("Unprotected native shell open reached")

    # CPython audit runs before ShellExecute, so the failing test cannot open UI.
    sys.addaudithook(audit)
    with pytest.raises(RuntimeError, match="External I/O is disabled"):
        os.startfile(sentinel)
    assert attempts == []
