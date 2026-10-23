import httpx
import pytest
from adix import diagnostics


@pytest.mark.parametrize("payload", [{"models": None}, {"models": "bad"}, [], {"models": [None, {"name": "qwen", "size": 123}]}])
def test_malformed_local_model_response_does_not_break_hardware_checks(monkeypatch, payload):
    # Only replace the external loopback HTTP transport; real inspection code runs.
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=payload))
    real_client = httpx.Client
    monkeypatch.setattr(diagnostics.httpx, "Client", lambda **kwargs: real_client(transport=transport, **kwargs))
    result = diagnostics.inspect_system()
    assert result["ram_gb"] > 0
    assert isinstance(result["ollama"]["models"], list)
    assert result["voice"]["verifier"] == "not_configured"
