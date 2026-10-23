import time
import asyncio
import httpx
import pytest
from fastapi.testclient import TestClient
from adix.app import create_app
from adix.ai.adapter import LocalModel
from adix.ai.adapter import LocalAIError
from adix.ai.checks import AiChecks


@pytest.fixture
def client(tmp_path):
    def handler(request):
        path = request.url.path
        if path == "/api/version":
            return httpx.Response(200, json={"version": "test"})
        if path == "/api/tags":
            return httpx.Response(
                200,
                json={"models": [{"name": "qwen3.5:4b", "size": 3, "digest": "a" * 64}]},
            )
        if path == "/api/show":
            return httpx.Response(200, json={"model_info": {"general.architecture": "qwen35"}})
        if path == "/api/chat":
            return httpx.Response(
                200,
                json={
                    "message": {"content": "ADIX বাংলা हिन्दी English\ndef add(a,b): return a+b"},
                    "done": True,
                    "eval_count": 4,
                    "eval_duration": 1000000000,
                },
            )
        raise AssertionError(path)

    checks = AiChecks(LocalModel(transport=httpx.MockTransport(handler)), tmp_path / "checks.json")
    with TestClient(
        create_app(tmp_path / "state.sqlite3", ai_checks=checks, manage_runtime=False)
    ) as c:
        yield c


def auth(c):
    return {"X-Adix-Token": c.get("/api/session").json()["token"]}


def test_fixed_check_api_rejects_custom_prompts_and_keeps_owner_lock(client):
    assert client.post("/api/ai/checks", json={}, headers=auth(client)).status_code == 202
    assert (
        client.post(
            "/api/ai/checks", json={"prompt": "run a command"}, headers=auth(client)
        ).status_code
        == 422
    )
    assert client.post("/api/ai/checks", json={}).status_code == 403
    assert (
        client.post("/api/requests", json={"verified": True}, headers=auth(client)).status_code
        == 403
    )
    assert client.get("/api/snapshot").json()["voice"]["capturing"] is False
    for _ in range(100):
        state = client.get("/api/ai/status").json()["check"]
        if state["state"] != "running":
            break
        time.sleep(0.01)
    assert state["state"] == "completed"
    assert [r["id"] for r in state["results"]] == ["bn", "en", "code"]
    assert all(r["review"] == "Human quality review required" for r in state["results"])


def test_check_results_survive_restart_without_replaying_requests(client, tmp_path):
    client.post("/api/ai/checks", json={}, headers=auth(client))
    for _ in range(100):
        status = client.get("/api/ai/status").json()
        if status["check"]["state"] != "running":
            break
        time.sleep(0.01)
    restored = AiChecks(LocalModel(), tmp_path / "checks.json").snapshot()
    assert len(restored["check"]["results"]) == 3


def test_in_progress_checks_recovered_as_interrupted(tmp_path):
    (tmp_path / "checks.json").write_text('{"state":"running","results":[],"id":"old"}')
    assert (
        AiChecks(LocalModel(), tmp_path / "checks.json").snapshot()["check"]["state"]
        == "interrupted"
    )


def test_concurrent_generation_is_rejected_and_stop_cancels_http_request(tmp_path):
    async def scenario():
        entered = asyncio.Event()
        cancelled = asyncio.Event()

        async def handler(request):
            path = request.url.path
            if path == "/api/version":
                return httpx.Response(200, json={"version": "test"})
            if path == "/api/tags":
                return httpx.Response(200, json={"models": [{"name": "qwen3.5:4b"}]})
            if path == "/api/show":
                return httpx.Response(200, json={"model_info": {"general.architecture": "qwen35"}})
            if path == "/api/chat":
                entered.set()
                try:
                    await asyncio.Event().wait()
                finally:
                    cancelled.set()
            raise AssertionError(path)

        model = LocalModel(transport=httpx.MockTransport(handler))
        service = AiChecks(model, tmp_path / "cancel.json")
        service.start()
        await asyncio.wait_for(entered.wait(), 1)
        with pytest.raises(LocalAIError, match="already running"):
            service.start()
        with pytest.raises(LocalAIError, match="busy"):
            await model.generate([{"role": "user", "content": "Hello"}])
        service.report_path = tmp_path / "locked-report.json"
        service.report_path.mkdir()
        await service.close()
        assert cancelled.is_set()
        assert service.snapshot()["check"]["state"] == "cancelled"
        assert service.snapshot()["check"]["results"] == []
        assert "save" in service.snapshot()["check"]["storage_error"]

    asyncio.run(scenario())


def test_missing_model_never_downloads_or_generates(tmp_path):
    seen = []

    def handler(request):
        seen.append(request.url.path)
        return httpx.Response(
            200,
            json={"version": "test"} if request.url.path == "/api/version" else {"models": []},
        )

    async def scenario():
        service = AiChecks(
            LocalModel(transport=httpx.MockTransport(handler)),
            tmp_path / "missing.json",
        )
        service.start()
        await service.task
        assert service.snapshot()["availability"]["state"] == "model_missing"
        assert service.snapshot()["check"]["state"] == "failed"
        assert seen == ["/api/version", "/api/tags"]

    asyncio.run(scenario())
