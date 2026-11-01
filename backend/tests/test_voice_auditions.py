"""Public fixed-phrase setup checks never exercise real inference or owner identity."""

import asyncio
import json
import time
import uuid

import pytest

from adix.speech.auditions import VoiceAuditions, VoiceAuditionError
from adix.speech.router import SpeechEvidence, SpeechRouter
from test_speech_provider_policy import CloudFixture, LocalFixture, configured


def setup(tmp_path, mode="cloud_only"):
    settings, route, provider = configured(mode)
    local, cloud = LocalFixture(), CloudFixture()
    router = SpeechRouter(settings, local, cloud_client=cloud)
    service = VoiceAuditions(router, tmp_path / "auditions")
    return service, router, settings, route, provider, local, cloud


def start(service, request_id=None):
    return service.start(request_id or str(uuid.uuid4()), service.snapshot()["plan"]["digest"], True)


async def finish(service):
    await asyncio.wait_for(asyncio.shield(service.task), 3)
    return service.snapshot()


def test_plan_previews_only_fixed_four_pairs_without_starting_audio(tmp_path):
    service, _router, _settings, _route, _provider, local, cloud = setup(tmp_path)
    snapshot = service.snapshot()
    assert snapshot["run"] is None and snapshot["plan"]["ready"] is True
    cases = snapshot["plan"]["cases"]
    assert [case["id"] for case in cases] == ["adex_en", "adex_bn", "mimi_en", "mimi_bn"]
    assert [case["selection"]["voice_id"] for case in cases] == ["Puck", "Puck", "Aoede", "Aoede"]
    assert all(case["text"] and len(case["text"]) < 280 for case in cases)
    assert local.calls == cloud.calls == []


@pytest.mark.parametrize("consent", [False, 1, "true", None])
def test_start_requires_strict_explicit_consent_without_calls(tmp_path, consent):
    service, *_rest, cloud = setup(tmp_path)
    with pytest.raises(VoiceAuditionError) as error:
        service.start(str(uuid.uuid4()), service.snapshot()["plan"]["digest"], consent)
    assert error.value.code == "audition_consent_required"
    assert cloud.calls == []


@pytest.mark.parametrize("request_id", ["../escape", "NOT-A-UUID", 4])
def test_request_identity_cannot_escape_storage(tmp_path, request_id):
    service, *_rest = setup(tmp_path)
    with pytest.raises(VoiceAuditionError):
        service.start(request_id, service.snapshot()["plan"]["digest"], True)


def test_changed_consent_plan_is_denied_before_synthesis(tmp_path):
    service, _router, settings, *_rest, cloud = setup(tmp_path)
    digest = service.snapshot()["plan"]["digest"]
    settings.mode = "local_only"
    with pytest.raises(VoiceAuditionError) as error:
        service.start(str(uuid.uuid4()), digest, True)
    assert error.value.code == "audition_plan_changed" and cloud.calls == []


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["local_only", "cloud_only"])
async def test_four_cases_use_actual_shared_router_and_need_manual_review(tmp_path, mode):
    service, _router, _settings, *_rest, local, cloud = setup(tmp_path, mode)
    start(service)
    snapshot = await finish(service)
    assert snapshot["run"]["state"] == "completed"
    assert len(local.calls if mode == "local_only" else cloud.calls) == 4
    assert not (cloud.calls if mode == "local_only" else local.calls)
    for case in snapshot["run"]["cases"]:
        assert case["state"] == "generated" and case["elapsed_ms"] >= 0
        assert case["review"] == {"clarity": "not_reviewed", "voice_match": "not_reviewed"}
        assert case["audio_url"].endswith(f"/{case['id']}")
        assert service.audio_path(snapshot["run"]["run_id"], case["id"]).is_file()
    assert "authorization_ready" not in json.dumps(snapshot)


@pytest.mark.anyio
async def test_request_replay_is_idempotent_before_after_completion_and_restart(tmp_path):
    service, router, *_rest, cloud = setup(tmp_path)
    request_id = str(uuid.uuid4())
    first = start(service, request_id)
    assert start(service, request_id)["run"]["run_id"] == first["run"]["run_id"]
    await finish(service)
    start(service, request_id)
    restored = VoiceAuditions(router, service.output_dir)
    assert start(restored, request_id)["run"]["state"] == "completed"
    assert len(cloud.calls) == 4


@pytest.mark.anyio
async def test_reviews_are_separate_user_opinions_and_persist(tmp_path):
    service, router, *_rest = setup(tmp_path)
    start(service)
    result = await finish(service)
    run_id = result["run"]["run_id"]
    reviewed = service.review(run_id, "adex_bn", "clear", "matches")
    assert reviewed["run"]["cases"][1]["review"] == {"clarity": "clear", "voice_match": "matches"}
    restored = VoiceAuditions(router, service.output_dir)
    assert restored.snapshot()["run"]["cases"][1]["review"] == reviewed["run"]["cases"][1]["review"]
    with pytest.raises(VoiceAuditionError):
        service.review(run_id, "adex_bn", "identity_approved", "matches")


@pytest.mark.anyio
async def test_failure_stops_after_one_request_and_redacts_provider_body(tmp_path):
    service, *_rest, cloud = setup(tmp_path)
    cloud.failure = RuntimeError("PRIVATE PROVIDER BODY")
    start(service)
    result = await finish(service)
    assert result["run"]["state"] == "failed" and len(cloud.calls) == 1
    assert result["run"]["cases"][0]["state"] == "failed"
    assert all(case["state"] == "not_run" for case in result["run"]["cases"][1:])
    assert "PRIVATE" not in json.dumps(result)


@pytest.mark.anyio
async def test_stop_rejects_late_result_and_never_calls_shared_router_cancel(tmp_path, monkeypatch):
    service, router, *_rest, cloud = setup(tmp_path)
    original = cloud.synthesize
    entered = asyncio.Event()
    async def delayed(*args, **kwargs):
        entered.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            pass
        return await original(*args, **kwargs)
    cloud.synthesize = delayed
    async def forbidden_cancel():
        raise AssertionError("Audition must cancel only its own synthesis caller")
    monkeypatch.setattr(router, "cancel", forbidden_cancel)
    start(service)
    await asyncio.wait_for(entered.wait(), 1)
    assert await service.cancel()
    result = await finish(service)
    assert result["run"]["state"] == "cancelled"
    assert all("audio_url" not in case for case in result["run"]["cases"])
    assert not list(service.output_dir.rglob("*.wav"))


@pytest.mark.anyio
async def test_audition_contention_does_not_interrupt_another_speech_caller(tmp_path):
    service, router, *_rest, cloud = setup(tmp_path)
    entered, release = asyncio.Event(), asyncio.Event()
    original = cloud.synthesize
    async def delayed(*args, **kwargs):
        entered.set()
        await release.wait()
        return await original(*args, **kwargs)
    cloud.synthesize = delayed
    unrelated = asyncio.create_task(router.synthesize("Another public phrase", router.select("en", "male"),
                                                    tmp_path / "other.wav", deadline=time.monotonic() + 5))
    try:
        await asyncio.wait_for(entered.wait(), 1)
        start(service)
        result = await finish(service)
        assert result["run"]["state"] == "failed" and not unrelated.done()
        assert not await service.cancel()
        release.set()
        assert (await unrelated).path.is_file()
    finally:
        release.set()
        await asyncio.gather(unrelated, return_exceptions=True)


@pytest.mark.anyio
async def test_policy_change_denies_late_clip_and_review(tmp_path):
    service, _router, settings, *_rest, cloud = setup(tmp_path)
    original = cloud.synthesize
    async def change(*args, **kwargs):
        data = await original(*args, **kwargs)
        settings.cloud_enabled = False
        return data
    cloud.synthesize = change
    start(service)
    result = await finish(service)
    assert result["run"]["state"] == "failed" and result["run"]["stale"]
    assert len(cloud.calls) == 1 and all("audio_url" not in case for case in result["run"]["cases"])
    with pytest.raises(VoiceAuditionError):
        service.review(result["run"]["run_id"], "adex_en", "clear", "matches")


@pytest.mark.anyio
async def test_tampered_audio_is_never_playable_or_reviewable(tmp_path):
    service, *_rest = setup(tmp_path)
    start(service)
    result = await finish(service)
    run_id = result["run"]["run_id"]
    path = service.audio_path(run_id, "adex_en")
    path.write_bytes(b"tampered")
    assert "audio_url" not in service.snapshot()["run"]["cases"][0]
    with pytest.raises(VoiceAuditionError):
        service.audio_path(run_id, "adex_en")
    with pytest.raises(VoiceAuditionError):
        service.review(run_id, "adex_en", "clear", "matches")


@pytest.mark.anyio
async def test_wrong_request_evidence_cannot_become_generated_audio(tmp_path, monkeypatch):
    service, router, *_rest = setup(tmp_path)
    original = router.synthesize
    async def wrong(*args, **kwargs):
        evidence = await original(*args, **kwargs)
        return SpeechEvidence(evidence.path, evidence.selection, "0" * 64, evidence.audio_sha256)
    monkeypatch.setattr(router, "synthesize", wrong)
    start(service)
    result = await finish(service)
    assert result["run"]["state"] == "failed"
    assert all("audio_url" not in case for case in result["run"]["cases"])


@pytest.mark.anyio
async def test_restart_interrupts_saved_running_report_without_replay(tmp_path):
    service, router, *_rest, cloud = setup(tmp_path)
    start(service)
    result = await finish(service)
    report = service.output_dir / result["run"]["run_id"] / "report.json"
    value = json.loads(report.read_text(encoding="utf-8"))
    value["run"]["state"] = "running"
    value["run"]["cases"][0]["state"] = "running"
    report.write_text(json.dumps(value), encoding="utf-8")
    cloud.calls.clear()
    restored = VoiceAuditions(router, service.output_dir)
    assert restored.snapshot()["run"]["state"] == "interrupted"
    assert cloud.calls == []


def test_corrupt_storage_does_not_prevent_app_construction_or_start_cloud(tmp_path):
    service, router, *_rest, cloud = setup(tmp_path)
    (service.output_dir / "latest.json").write_text("{broken", encoding="utf-8")
    restored = VoiceAuditions(router, service.output_dir)
    result = restored.snapshot()
    assert not result["plan"]["ready"] and result["plan"]["error_code"] == "audition_storage_invalid"
    with pytest.raises(VoiceAuditionError):
        start(restored)
    assert cloud.calls == []


def test_cache_capacity_denies_without_deleting_existing_run_folders(tmp_path):
    service, *_rest, cloud = setup(tmp_path)
    for _ in range(12):
        (service.output_dir / str(uuid.uuid4())).mkdir()
    assert service.snapshot()["plan"]["error_code"] == "audition_storage_full"
    with pytest.raises(VoiceAuditionError) as error:
        start(service)
    assert error.value.code == "audition_storage_full"
    assert len([path for path in service.output_dir.iterdir() if path.is_dir()]) == 12 and cloud.calls == []


@pytest.mark.parametrize("run_id,case_id", [("../escape", "adex_en"), (str(uuid.uuid4()), "../escape")])
def test_audio_identity_cannot_escape_fixed_case_storage(tmp_path, run_id, case_id):
    service, *_rest = setup(tmp_path)
    with pytest.raises(VoiceAuditionError):
        service.audio_path(run_id, case_id)


@pytest.mark.anyio
async def test_exact_cancel_fences_delayed_start_across_restart(tmp_path):
    service, router, *_rest, cloud = setup(tmp_path)
    request_id = str(uuid.uuid4())
    assert not await service.cancel(request_id)
    restored = VoiceAuditions(router, service.output_dir)
    with pytest.raises(VoiceAuditionError) as error:
        start(restored, request_id)
    assert error.value.code == "audition_cancelled" and cloud.calls == []


@pytest.mark.anyio
async def test_global_stop_even_idle_fences_a_pre_stop_consent_plan(tmp_path):
    service, *_rest, cloud = setup(tmp_path)
    digest = service.snapshot()["plan"]["digest"]
    assert not await service.cancel()
    with pytest.raises(VoiceAuditionError) as error:
        service.start(str(uuid.uuid4()), digest, True)
    assert error.value.code == "audition_plan_changed" and cloud.calls == []


@pytest.mark.anyio
async def test_cancel_before_first_coroutine_step_cannot_leave_running_report(tmp_path):
    service, *_rest, cloud = setup(tmp_path)
    result = start(service)
    assert await service.cancel(result["run"]["run_id"])
    assert service.snapshot()["run"]["state"] == "cancelled"
    assert cloud.calls == []


@pytest.mark.anyio
async def test_repeated_start_while_a_case_is_awaited_keeps_its_owned_state(tmp_path):
    service, *_rest, cloud = setup(tmp_path)
    entered, release = asyncio.Event(), asyncio.Event()
    original = cloud.synthesize
    async def delayed(*args, **kwargs):
        entered.set()
        await release.wait()
        return await original(*args, **kwargs)
    cloud.synthesize = delayed
    request_id = str(uuid.uuid4())
    start(service, request_id)
    await asyncio.wait_for(entered.wait(), 1)
    start(service, request_id)
    assert not await service.cancel(str(uuid.uuid4()))
    release.set()
    result = await finish(service)
    assert result["run"]["state"] == "completed"
    assert all(case["state"] == "generated" for case in result["run"]["cases"])
    assert len(cloud.calls) == 4


@pytest.mark.anyio
async def test_persisted_raw_error_text_is_not_exposed_on_restart(tmp_path):
    service, router, *_rest = setup(tmp_path)
    start(service)
    result = await finish(service)
    path = service.output_dir / result["run"]["run_id"] / "report.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    report["run"]["error_code"] = "PRIVATE raw body"
    path.write_text(json.dumps(report), encoding="utf-8")
    restored = VoiceAuditions(router, service.output_dir)
    result = restored.snapshot()
    assert result["plan"]["error_code"] == "audition_storage_invalid"
    assert "PRIVATE" not in json.dumps(result)


@pytest.mark.anyio
@pytest.mark.parametrize("code", ["quota_exceeded", "missing_credential", "authentication_failed"])
async def test_known_provider_setup_failures_remain_actionable_safe_codes(tmp_path, code):
    from adix.speech.google_tts import GoogleTTSError
    service, *_rest, cloud = setup(tmp_path)
    cloud.failure = GoogleTTSError(code)
    start(service)
    result = await finish(service)
    assert result["run"]["error_code"] == code


@pytest.mark.anyio
async def test_noncooperative_client_cleanup_is_bounded_and_cannot_publish_late(tmp_path):
    service, router, *_rest, cloud = setup(tmp_path)
    entered, release = asyncio.Event(), asyncio.Event()
    original = cloud.synthesize
    async def stubborn(*args, **kwargs):
        entered.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            await release.wait()
        return await original(*args, **kwargs)
    cloud.synthesize = stubborn
    start(service)
    await asyncio.wait_for(entered.wait(), 1)
    try:
        before = time.monotonic()
        assert await asyncio.wait_for(service.cancel(), 2.9)
        assert time.monotonic() - before < 2.8
        assert service.snapshot()["run"]["state"] == "cancelled"
        from adix.speech.router import SpeechRouterError
        with pytest.raises(SpeechRouterError, match="speech_busy_or_closed"):
            await router.synthesize("Must not overlap", router.select("en", "male"),
                                    tmp_path / "denied.wav", deadline=time.monotonic() + 5)
    finally:
        release.set()
        operation = router._active
        if operation:
            await asyncio.gather(operation, return_exceptions=True)
    assert not list(service.output_dir.rglob("*.wav"))
    assert all("audio_url" not in case for case in service.snapshot()["run"]["cases"])


def test_initial_metadata_write_failure_denies_before_any_provider_call(tmp_path, monkeypatch):
    service, *_rest, cloud = setup(tmp_path)
    def storage_down(*_args):
        raise OSError("Controlled storage failure")
    monkeypatch.setattr("adix.speech.auditions.atomic_write", storage_down)
    with pytest.raises(VoiceAuditionError) as error:
        start(service)
    assert error.value.code == "audition_storage_failed" and cloud.calls == []


@pytest.mark.anyio
async def test_changed_voice_plan_blocks_old_audio_and_keeps_reviews_historical(tmp_path):
    service, _router, settings, *_rest = setup(tmp_path)
    start(service)
    result = await finish(service)
    run_id = result["run"]["run_id"]
    service.review(run_id, "adex_en", "clear", "matches")
    settings.mode = "local_only"
    state = service.snapshot()
    assert state["run"]["stale"]
    assert state["run"]["cases"][0]["review"]["clarity"] == "clear"
    assert all("audio_url" not in row for row in state["run"]["cases"])
    with pytest.raises(VoiceAuditionError):
        service.audio_path(run_id, "adex_en")
