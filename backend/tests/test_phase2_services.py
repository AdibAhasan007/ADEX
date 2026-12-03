import tempfile
from pathlib import Path
from unittest.mock import patch
import pytest
from PIL import Image

from adix.services.diagnostics import inspect_all_dependencies, get_tesseract_info
from adix.services.startup import load_startup_preferences, save_startup_preferences
from adix.services.dictation import DictationManager
from adix.services.ocr import perform_document_ocr, preprocess_image_for_ocr
from adix.services.email_service import (
    get_safe_email_config,
    save_email_config,
    prepare_email_draft,
    send_email_with_confirmation,
)
from adix.tasks.game_builder import create_game_project
from adix.tasks.android_builder import scaffold_flutter_project
from adix.tasks.ios_builder import scaffold_swift_project, build_ios_project


def test_system_diagnostics_inspection():
    deps = inspect_all_dependencies()
    assert "python" in deps
    assert deps["python"]["installed"] is True
    assert "tesseract" in deps
    assert "rust" in deps
    assert "ollama" in deps
    assert "flutter" in deps
    assert "ffmpeg" in deps


def test_tesseract_diagnostics():
    info = get_tesseract_info()
    assert info["name"] == "Tesseract OCR"
    assert "required_for" in info
    assert "setup_instructions" in info


def test_startup_preferences_persistence():
    with tempfile.TemporaryDirectory() as tmp_dir:
        fake_pref = Path(tmp_dir) / "startup_preferences.json"
        with patch("adix.services.startup.get_preferences_path", return_value=fake_pref):
            with patch("adix.services.startup.set_windows_run_registry", return_value=True):
                with patch("adix.services.startup.check_windows_run_registry", return_value=True):
                    saved = save_startup_preferences({
                        "start_on_boot": True,
                        "start_minimized": False,
                        "start_listening": False,
                        "show_notification": True,
                    })
                    assert saved["start_on_boot"] is True
                    assert saved["start_minimized"] is False
                    assert saved["is_registered_in_windows"] is True

                    loaded = load_startup_preferences()
                    assert loaded["start_on_boot"] is True


def test_dictation_sensitive_window_blocking():
    manager = DictationManager()
    with patch.object(manager, "get_active_window_info", return_value={"hwnd": 1234, "title": "KeePass - Enter Master Password", "is_sensitive": True}):
        res = manager.inject_text("SecretPhrase123")
        assert res["success"] is False
        assert res["reason"] == "blocked_sensitive_window"
        assert res["chars"] == 0


def test_dictation_unsupported_platform_never_claims_injection():
    manager = DictationManager()
    with patch.object(manager, "get_active_window_info", return_value={"hwnd": 5678, "title": "Notepad - Untitled", "is_sensitive": False}):
        with patch("sys.platform", "linux"):
            res = manager.inject_text("Hello World! বাংলা পরীক্ষা।")
            assert res["success"] is False
            assert res["chars"] == 0
            assert manager.total_chars_injected == 0


def test_ocr_image_preprocessing_and_extraction():
    with tempfile.TemporaryDirectory() as tmp_dir:
        img_path = Path(tmp_dir) / "sample_doc.png"
        img = Image.new("RGB", (200, 80), color=(255, 255, 255))
        img.save(img_path)

        prep = preprocess_image_for_ocr(img_path)
        assert prep.exists()

        with patch("adix.services.ocr.run_tesseract_on_image", return_value={"text": "Verified OCR Text Output", "word_count": 4, "stderr": ""}):
            result = perform_document_ocr(img_path, lang="eng+ben")
            assert result["success"] is True
            assert result["file_type"] == "image"
            assert result["total_words"] == 4
            assert "Verified OCR Text Output" in result["combined_text"]


def test_email_service_explicit_confirmation_gate():
    draft = prepare_email_draft(
        recipients=["test@example.com"],
        subject="ADIX Security Notice",
        body="This is an automated report.",
    )
    assert draft["status"] == "draft_ready"
    assert draft["requires_explicit_confirmation"] is True

    # Must reject if confirmed is False
    with pytest.raises(PermissionError, match="Explicit user confirmation"):
        send_email_with_confirmation(draft, confirmed=False)


def test_email_config_password_masking():
    with tempfile.TemporaryDirectory() as tmp_dir:
        fake_cfg = Path(tmp_dir) / "email_config.json"
        with patch("adix.services.email_service.get_config_path", return_value=fake_cfg):
            save_email_config({
                "smtp_host": "smtp.gmail.com",
                "smtp_port": 587,
                "username": "adib@example.com",
                "password": "SuperSecretPassword123",
            })
            safe = get_safe_email_config()
            assert safe["configured"] is True
            assert safe["smtp_host"] == "smtp.gmail.com"
            assert safe["password"] == "••••••••"  # Password must NEVER be exposed in cleartext


def test_game_generator_types():
    with tempfile.TemporaryDirectory() as tmp_dir:
        out_base = Path(tmp_dir)

        # 1. Snake Game
        snake_res = create_game_project("snake", "Retro Cyber Snake", out_base / "snake")
        assert snake_res["success"] is True
        assert snake_res["game_type"] == "snake"
        snake_html = Path(snake_res["entry_html"]).read_text(encoding="utf-8")
        assert "gameCanvas" in snake_html
        assert "resetGame" in snake_html
        assert Path(snake_res["zip_path"]).is_file()

        # 2. Breakout Game
        breakout_res = create_game_project("breakout", "Neon Breakout", out_base / "breakout")
        assert breakout_res["success"] is True
        assert breakout_res["game_type"] == "breakout"
        breakout_html = Path(breakout_res["entry_html"]).read_text(encoding="utf-8")
        assert "paddleWidth" in breakout_html
        assert "brickRowCount" in breakout_html

        # 3. Space Shooter Game
        shooter_res = create_game_project("space_shooter", "Galaxy Defender", out_base / "shooter")
        assert shooter_res["success"] is True
        assert shooter_res["game_type"] == "space_shooter"
        shooter_html = Path(shooter_res["entry_html"]).read_text(encoding="utf-8")
        assert "plasma bolts" in shooter_html
        assert "bullets" in shooter_html


def test_android_builder_scaffolding():
    with tempfile.TemporaryDirectory() as tmp_dir:
        project_dir = Path(tmp_dir) / "test_adix_android"
        scaffold_flutter_project(project_dir, "test_adix_android")
        assert (project_dir / "pubspec.yaml").is_file()
        assert (project_dir / "lib" / "main.dart").is_file()
        pubspec_text = (project_dir / "pubspec.yaml").read_text(encoding="utf-8")
        assert "flutter:" in pubspec_text


def test_ios_builder_truthful_platform_reporting():
    with tempfile.TemporaryDirectory() as tmp_dir:
        project_dir = Path(tmp_dir) / "test_adix_ios"
        scaffold_swift_project(project_dir, "AdixIOSApp")
        assert (project_dir / "Package.swift").is_file()
        assert (project_dir / "Sources" / "AdixIOSApp" / "ContentView.swift").is_file()

        with patch("sys.platform", "win32"):
            res = build_ios_project(project_dir)
            assert res["success"] is False
            assert res["status"] == "BLOCKED_BY_ENVIRONMENT"
            assert "Xcode" in res["message"]
            assert Path(res["source_zip_path"]).is_file()
