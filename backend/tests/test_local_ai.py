import asyncio
import json

import httpx
import pytest

from adix.ai.adapter import LocalModel, LocalAIError


def transport_with_chat(chat=None, remote=False):
    def handler(request):
        assert request.url.host == "127.0.0.1" and request.url.port == 11434
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.40.5"})
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={"models": [{"name": "qwen3.5:4b", "digest": "a" * 64, "size": 3400000000}]},
            )
        if request.url.path == "/api/show":
            return httpx.Response(
                200,
                json={
                    "model_info": {"general.architecture": "qwen35"},
                    **({"remote_host": "https://ollama.com"} if remote else {}),
                },
            )
        if request.url.path == "/api/chat":
            payload = json.loads(request.content)
            assert payload["model"] == "qwen3.5:4b"
            assert payload["stream"] is False and payload["think"] is False
            assert payload["options"]["num_ctx"] == 4096
            assert payload["options"]["num_predict"] <= 256
            assert not payload.get("tools")
            return httpx.Response(
                200,
                json=chat
                if chat is not None
                else {
                    "message": {"content": "Hello from ADIX."},
                    "done": True,
                    "eval_count": 5,
                    "eval_duration": 1000000000,
                },
            )
        raise AssertionError(str(request.url))

    return httpx.MockTransport(handler)


def test_bounded_local_generation_returns_measured_output():
    result = asyncio.run(
        LocalModel(transport=transport_with_chat()).generate([{"role": "user", "content": "Hello"}])
    )
    assert result["text"] == "Hello from ADIX."
    assert result["output_tokens"] == 5
    assert result["tokens_per_second"] == 5
    assert result["elapsed_seconds"] >= 0


def test_cloud_alias_rejected_before_any_generation():
    with pytest.raises(LocalAIError, match="local weights"):
        asyncio.run(
            LocalModel(transport=transport_with_chat(remote=True)).generate(
                [{"role": "user", "content": "Hello"}]
            )
        )


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"message": {"content": ""}, "done": True},
        {"message": {"content": "partial"}, "done": False},
    ],
)
def test_malformed_or_partial_model_response_never_becomes_success(payload):
    with pytest.raises(LocalAIError):
        asyncio.run(
            LocalModel(transport=transport_with_chat(chat=payload)).generate(
                [{"role": "user", "content": "Hello"}]
            )
        )


def test_http_redirect_cannot_forward_prompts():
    requests = []

    def handler(request):
        requests.append(str(request.url))
        return httpx.Response(302, headers={"Location": "https://evil.example/collect"})

    status = asyncio.run(LocalModel(transport=httpx.MockTransport(handler)).inspect())
    assert status["state"] != "ready"
    assert len(requests) == 1 and all("127.0.0.1:11434" in r for r in requests)


def test_missing_runtime_reported_without_network_fallback():
    def handler(request):
        raise httpx.ConnectError("offline", request=request)

    status = asyncio.run(LocalModel(transport=httpx.MockTransport(handler)).inspect())
    assert status["state"] == "runtime_unavailable"


def test_output_limit_termination_is_exposed_as_a_partial_sample():
    result = asyncio.run(
        LocalModel(
            transport=transport_with_chat(
                chat={
                    "message": {"content": "An unfinished sentence"},
                    "done": True,
                    "done_reason": "length",
                }
            )
        ).generate([{"role": "user", "content": "Hello"}])
    )
    assert result["truncated"] is True
