import os
from pathlib import Path
import subprocess
import sys
import threading
import time

from adix.speech import bengali_service as speech


def fake_runtime(monkeypatch, script):
    monkeypatch.setattr(speech, "worker_runtime", lambda: (sys._base_executable, dict(os.environ)))
    monkeypatch.setattr(speech, "WORKER_SCRIPT", script)
    return speech.BengaliSpeechService()


def test_startup_and_response_timeout_reap_worker_without_newline(monkeypatch, tmp_path):
    # Isolate the caller process so a regression cannot hang the test harness.
    module = Path(speech.__file__).resolve()
    env = {**os.environ, "PYTHONPATH": str(module.parents[2])}
    script = """
import os, sys, time
from adix.speech import bengali_service as s
s.worker_runtime = lambda: (sys._base_executable, dict(os.environ))
s.WORKER_SCRIPT = 'import time; time.sleep(10)'
service = s.BengaliSpeechService()
try:
    started = time.monotonic()
    assert not service._ensure_worker(timeout=0.15)
    assert time.monotonic() - started < 3
    assert service._proc is None
finally:
    service.close()
"""
    result = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True, timeout=5)
    assert result.returncode == 0, result.stderr


def test_close_interrupts_stalled_synthesis_and_worker_is_isolated(monkeypatch, tmp_path):
    commands = []
    original = speech.subprocess.Popen

    def spawn(command, **kwargs):
        commands.append(command)
        return original(command, **kwargs)

    monkeypatch.setattr(speech.subprocess, "Popen", spawn)
    service = fake_runtime(monkeypatch, 'import json,time; print(json.dumps({"status":"ready"}),flush=True); input(); time.sleep(10)')
    assert service._ensure_worker(timeout=1)
    results = []
    worker = threading.Thread(target=lambda: results.append(service.synthesize_to_file("test", "Tapan", tmp_path / "voice.wav", timeout=1)), daemon=True)
    worker.start()
    time.sleep(0.05)
    started = time.monotonic()
    service.close()
    worker.join(timeout=2)
    assert not worker.is_alive()
    assert time.monotonic() - started < 2
    assert results == [False]
    assert "-S" in commands[0]
    assert service._proc is None


def test_response_deadline_does_not_reuse_stale_output(monkeypatch, tmp_path):
    service = fake_runtime(monkeypatch, 'import json,time; print(json.dumps({"status":"ready"}),flush=True); input(); time.sleep(10)')
    output = tmp_path / "existing.wav"
    output.write_bytes(b"previous-output")
    started = time.monotonic()
    try:
        assert not service.synthesize_to_file("test", "Tapan", output, timeout=0.15)
        assert time.monotonic() - started < 3
        assert service._proc is None
        assert output.read_bytes() == b"previous-output"
    finally:
        service.close()


def test_worker_drains_stderr_and_reuses_successful_process(monkeypatch, tmp_path):
    service = fake_runtime(monkeypatch, '''
import json,sys,wave
sys.stderr.write("x" * 100000); sys.stderr.flush()
print(json.dumps({"status":"ready"}),flush=True)
for line in sys.stdin:
    request = json.loads(line)
    with wave.open(request["out_path"],"wb") as audio:
        audio.setnchannels(1); audio.setsampwidth(2); audio.setframerate(16000)
        audio.writeframes(bytes(32000))
    print(json.dumps({"status":"ok"}),flush=True)
''')
    try:
        assert service.synthesize_to_file("test", "Tapan", tmp_path / "one.wav", timeout=2)
        first = service._proc
        assert service.synthesize_to_file("test", "Rashmi", tmp_path / "two.wav", timeout=2)
        assert service._proc is first
        assert (tmp_path / "two.wav").read_bytes().startswith(b"RIFF")
        assert not list(tmp_path.glob("*.tmp"))
    finally:
        service.close()
