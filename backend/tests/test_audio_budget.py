"""Audio reservations are bounded and durable without inventing token/cost usage."""

from adix.ai.usage_tracker import UsageTracker


def test_cloud_audio_allowance_survives_restart_and_separates_directions(tmp_path):
    path = tmp_path / "usage.json"
    usage = UsageTracker(path)
    assert usage.reserve_audio_request("tts", limit=2)
    assert usage.reserve_audio_request("tts", limit=2)
    assert not UsageTracker(path).reserve_audio_request("tts", limit=2)
    assert UsageTracker(path).reserve_audio_request("stt", limit=2)
    summary = UsageTracker(path).get_summary()
    assert summary["daily_audio_requests"] == {"tts": 2, "stt": 1}
    assert summary["audio_cost_metering"] == "unavailable"
    assert summary["total_output_tokens"] == 0


def test_failed_audio_reservation_cannot_allow_a_cloud_call(tmp_path, monkeypatch):
    usage = UsageTracker(tmp_path / "usage.json")
    import adix.ai.usage_tracker as module
    original = module.atomic_write
    def unavailable(*_args):
        raise OSError("PRIVATE storage failure")
    monkeypatch.setattr(module, "atomic_write", unavailable)
    assert not usage.reserve_audio_request("tts", limit=1)
    monkeypatch.setattr(module, "atomic_write", original)
    assert usage.reserve_audio_request("tts", limit=1)
    assert not usage.reserve_audio_request("tts", limit=1)
