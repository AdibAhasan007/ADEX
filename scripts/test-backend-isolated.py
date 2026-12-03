"""Run backend tests without the personal runtime, network, native input or captures.

Usage: .venv/Scripts/python.exe scripts/test-backend-isolated.py [pytest arguments]
Synthetic/native boundary fixtures do not establish microphone or owner accuracy.
"""

import base64
import os
import struct
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]


def blocked(*_args, **_kwargs):
    raise RuntimeError("External I/O is disabled in isolated backend checks.")


async def blocked_async(*_args, **_kwargs):
    import httpx
    raise httpx.ConnectError("Network disabled in isolated backend checks.")


def blocked_http(*_args, **_kwargs):
    import httpx
    raise httpx.ConnectError("Network disabled in isolated backend checks.")


async def fixture_conversation_audio(_text, _language, _gender, output_path, _service=None):
    # A silent WAV checks HTTP/file wiring without starting a real TTS worker.
    # Never interpret this fixture as synthesis or speech-quality evidence.
    import wave

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output_path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16000)
        audio.writeframes(bytes(16000 * 2))
    return output_path


class FixtureSourceAuditor:
    """Explicit app-wiring fixture, never a real worker/qualification acceptance."""
    def __init__(self, workspace, *_args, **_kwargs):
        self.workspace = workspace

    async def verify(self, authority, target):
        from adix.agent.verification import inspect_project_structure
        authority.validate_context(workspace=self.workspace)
        if "verify_project" not in authority.allowed_tools:
            raise PermissionError("Synthetic structural check exceeds authority.")
        return {**inspect_project_structure(self.workspace, authority.project_id, target), "isolated_app_fixture": True}

    async def cancel(self):
        return False

    async def close(self):
        return None


class FixtureBrowserAuditor(FixtureSourceAuditor):
    """App wiring never starts a real browser or manufactures browser evidence."""

    async def verify(self, authority, _profile):
        authority.validate_context(workspace=self.workspace)
        raise ValueError("Browser fixture requires an explicitly injected test transport.")


with tempfile.TemporaryDirectory(prefix="adix-backend-tests-", ignore_cleanup_errors=True) as temporary:
    for key in ("LOCALAPPDATA", "APPDATA", "ADIX_DATA_DIR"):
        os.environ[key] = temporary
    for key in ("OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY", "GROQ_API_KEY", "ADIX_ALLOW_TEST_BYPASS"):
        os.environ.pop(key, None)
    os.environ.update({
        "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
        "FLUTTER_SUPPRESS_ANALYTICS": "true", "FLUTTER_NO_VERSION_CHECK": "true",
        "ADIX_ISOLATED_TESTS": "1",
    })
    import ctypes

    import pytest

    bitmap = (
        b"BM" + struct.pack("<IHHI", 58, 0, 0, 54)
        + struct.pack("<IiiHHIIiiII", 40, 1, 1, 1, 24, 0, 4, 0, 0, 0, 0)
        + bytes([0, 0, 0, 0])
    )

    with ExitStack() as boundaries:
        # Cloud TTS uses urllib rather than httpx; block custom/default openers.
        boundaries.enter_context(patch("urllib.request.urlopen", side_effect=blocked))
        boundaries.enter_context(patch("urllib.request.OpenerDirector.open", side_effect=blocked))
        for name in ("open", "open_new", "open_new_tab"):
            boundaries.enter_context(patch(f"webbrowser.{name}", return_value=False))
        for package in ("adix", "backend.adix"):
            # An installed/qualified worker must never turn old app API fixtures
            # into native Docker jobs. Dedicated adapter/session tests keep their
            # real logic and explicitly inject only fixture transport boundaries.
            boundaries.enter_context(patch(f"{package}.app.SourceAuditAdapter", FixtureSourceAuditor))
            boundaries.enter_context(patch(f"{package}.app.BrowserAuditAdapter", FixtureBrowserAuditor))
            boundaries.enter_context(patch(f"{package}.app.synthesize_conversation_audio", side_effect=fixture_conversation_audio))
            for name in ("start_listener", "stop_listener"):
                boundaries.enter_context(patch(f"{package}.desktop.hotkey.GlobalHotkeyManager.{name}", return_value=None))
            boundaries.enter_context(patch(f"{package}.services.startup.set_windows_run_registry", return_value=True))
            boundaries.enter_context(patch(f"{package}.services.startup.check_windows_run_registry", return_value=False))
            boundaries.enter_context(patch(f"{package}.desktop.screen.ScreenManager.capture_screen", return_value={
                "success": True,
                "data_url": "data:image/bmp;base64," + base64.b64encode(bitmap).decode("ascii"),
                "width": 1, "height": 1, "format": "bmp", "source": "synthetic test fixture",
            }))
        if os.name == "nt":
            boundaries.enter_context(patch("os.startfile", side_effect=blocked))
            # API wiring fixtures may run the real dictation loop; sink the Win32
            # syscall itself, without delivering a single keystroke to a window.
            boundaries.enter_context(patch.object(ctypes.windll.user32, "SendInput", return_value=0))
        boundaries.enter_context(patch("smtplib.SMTP", side_effect=blocked))
        boundaries.enter_context(patch("smtplib.SMTP_SSL", side_effect=blocked))
        boundaries.enter_context(patch("httpx.HTTPTransport.handle_request", side_effect=blocked_http))
        boundaries.enter_context(patch("httpx.AsyncHTTPTransport.handle_async_request", side_effect=blocked_async))
        # The installed Anthropic SDK uses the separate httpx2 transport package.
        boundaries.enter_context(patch("httpx2.HTTPTransport.handle_request", side_effect=blocked))
        boundaries.enter_context(patch("httpx2.AsyncHTTPTransport.handle_async_request", side_effect=blocked))
        arguments = sys.argv[1:] or [str(ROOT / "backend/tests"), "-q", "--tb=short"]
        raise SystemExit(pytest.main(arguments))
