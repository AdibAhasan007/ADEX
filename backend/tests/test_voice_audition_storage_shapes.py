"""Malformed saved setup data must not prevent the assistant from starting."""

import json

import pytest

from adix.speech.auditions import VoiceAuditions
from test_voice_auditions import setup, start, finish


@pytest.mark.anyio
@pytest.mark.parametrize("invalid", [[], ""])
async def test_non_mapping_saved_case_is_unavailable_without_reset_or_inference(tmp_path, invalid):
    service, router, *_rest, cloud = setup(tmp_path)
    start(service)
    result = await finish(service)
    path = service.output_dir / result["run"]["run_id"] / "report.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    report["run"]["cases"][0] = invalid
    path.write_text(json.dumps(report), encoding="utf-8")
    before, calls = path.read_bytes(), len(cloud.calls)
    restored = VoiceAuditions(router, service.output_dir)
    status = restored.snapshot()
    assert status["plan"]["error_code"] == "audition_storage_invalid"
    assert not status["plan"]["ready"] and status["run"] is None
    assert path.read_bytes() == before and len(cloud.calls) == calls
