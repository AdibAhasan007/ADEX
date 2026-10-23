"""Unit tests for MediaSpecialist."""

from pathlib import Path
from unittest.mock import patch

import pytest
from backend.adix.specialists.media import MediaSpecialist


def test_media_preflight_truthful():
    status = MediaSpecialist.preflight()
    assert "ready" in status
    assert "ffmpeg" in status
    assert "ffprobe" in status
    assert "instructions" in status
    if not status["ready"]:
        assert "winget install Gyan.FFmpeg" in status["instructions"]


def test_media_probe_nonexistent_file():
    with pytest.raises(FileNotFoundError):
        MediaSpecialist.probe(Path("non_existent_media_file.mp4"))


def test_media_probe_fallback_when_ffprobe_missing(tmp_path):
    dummy_file = tmp_path / "sample.mp4"
    dummy_file.write_bytes(b"dummy video content")

    with patch.object(MediaSpecialist, "preflight", return_value={"ffprobe": False, "ready": False}):
        meta = MediaSpecialist.probe(dummy_file)
        assert meta["file_name"] == "sample.mp4"
        assert meta["size_bytes"] == len(b"dummy video content")
        assert meta["probed_by"] == "filesystem_stat"
        assert "Install FFmpeg" in meta["notice"]


def test_media_transform_missing_ffmpeg(tmp_path):
    in_file = tmp_path / "input.mp4"
    in_file.write_bytes(b"content")
    out_file = tmp_path / "output.mp4"

    with patch.object(MediaSpecialist, "preflight", return_value={"ffmpeg": False, "ready": False}):
        with pytest.raises(RuntimeError, match="FFmpeg is not installed"):
            MediaSpecialist.transform(in_file, out_file, "convert")


def test_media_transform_unsupported_op(tmp_path):
    in_file = tmp_path / "input.mp4"
    in_file.write_bytes(b"content")
    out_file = tmp_path / "output.mp4"

    with patch.object(MediaSpecialist, "preflight", return_value={"ffmpeg": True, "ready": True}):
        with pytest.raises(ValueError, match="Unsupported media operation"):
            MediaSpecialist.transform(in_file, out_file, "invalid_op")
