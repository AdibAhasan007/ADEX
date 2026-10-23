"""Unit tests for AudioDeviceManager."""

import numpy as np

from backend.adix.owner.devices import AudioDeviceManager


def test_list_devices_returns_structure():
    info = AudioDeviceManager.list_devices()
    assert "devices" in info
    assert "total_devices" in info
    assert "default_device" in info
    assert "hardware_status" in info
    assert info["total_devices"] > 0
    assert "name" in info["default_device"]
    assert "status" in info["default_device"]


def test_analyze_signal_quality_empty():
    res = AudioDeviceManager.analyze_signal_quality(np.array([], dtype=np.float32))
    assert res["quality_verdict"] == "Invalid / Empty Audio"
    assert res["rms"] == 0.0


def test_analyze_signal_quality_clean():
    t = np.linspace(0, 1.0, 16000, endpoint=False, dtype=np.float32)
    # 440 Hz tone with clean amplitude 0.2
    samples = 0.2 * np.sin(2 * np.pi * 440.0 * t)
    res = AudioDeviceManager.analyze_signal_quality(samples)
    assert res["duration_s"] == 1.0
    assert res["rms"] > 0.05
    assert not res["clipped"]
    assert res["quality_verdict"] == "Optimal / Clean"


def test_analyze_signal_quality_clipped():
    samples = np.ones(16000, dtype=np.float32) * 1.0
    res = AudioDeviceManager.analyze_signal_quality(samples)
    assert res["clipped"]
    assert res["quality_verdict"] == "Clipped / Distorted"


def test_analyze_signal_quality_silence():
    samples = np.zeros(16000, dtype=np.float32)
    res = AudioDeviceManager.analyze_signal_quality(samples)
    assert res["rms"] == 0.0
    assert res["quality_verdict"] == "Low Energy / Silent"
