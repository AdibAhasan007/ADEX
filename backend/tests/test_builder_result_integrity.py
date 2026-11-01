"""Native build results must refer to actual artifacts, never connected-device guesses."""

import json
from types import SimpleNamespace
import zipfile

import pytest

from adix.builders import AndroidBuilder, IOSBuilder
from adix.workspace.manager import WorkspaceManager


def ready(monkeypatch, builder):
    monkeypatch.setattr(builder, "preflight", lambda: {"ready": True, "tools": {"adb": True}, "summary": "Fixture toolchain"})


def test_exit_zero_without_apk_never_completes(tmp_path, monkeypatch):
    workspace = WorkspaceManager(tmp_path)
    AndroidBuilder.scaffold(workspace, "app", "Fixture", "")
    ready(monkeypatch, AndroidBuilder)
    monkeypatch.setattr(workspace, "execute_command", lambda *args, **kwargs: SimpleNamespace(exit_code=0, stdout="List of devices attached\nfixture\tdevice\n", stderr=""))
    result = AndroidBuilder.build_apk(workspace, "app")
    assert result["status"] == "build_failed"
    assert result["apk_path"] is None
    assert "verified_on_device" not in result["runtime_verification"]


def test_real_fixture_apk_can_complete_but_not_claim_device_test(tmp_path, monkeypatch):
    workspace = WorkspaceManager(tmp_path)
    AndroidBuilder.scaffold(workspace, "app", "Fixture", "")
    ready(monkeypatch, AndroidBuilder)

    def execute(project, argv, **kwargs):
        if argv[0] == "flutter":
            path = workspace.resolve_safe_path(project, "build/app/outputs/flutter-apk/app-debug.apk")
            path.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("AndroidManifest.xml", b"controlled fixture")
        return SimpleNamespace(exit_code=0, stdout="List of devices attached\nfixture\tdevice\n", stderr="")

    monkeypatch.setattr(workspace, "execute_command", execute)
    result = AndroidBuilder.build_apk(workspace, "app")
    assert result["status"] == "completed"
    assert result["artifact"]["size_bytes"] > 0
    assert len(result["artifact"]["sha256"]) == 64
    assert "verified_on_device" not in result["runtime_verification"]


def test_windows_wsl_build_refuses_unowned_linux_family(tmp_path, monkeypatch):
    workspace = WorkspaceManager(tmp_path)
    IOSBuilder.scaffold(workspace, "app", "Fixture", "")
    ready(monkeypatch, IOSBuilder)
    execute = []
    monkeypatch.setattr(workspace, "execute_command", lambda *args, **kwargs: execute.append(args))
    result = IOSBuilder.build_package(workspace, "app")
    assert result["status"] == "unsupported_environment"
    assert execute == []


def test_titles_are_encoded_as_dart_swift_and_yaml_literals(tmp_path):
    workspace = WorkspaceManager(tmp_path)
    title = 'Adib\'s "App": $value\nবাংলা\\test'
    AndroidBuilder.scaffold(workspace, "android", title, "")
    IOSBuilder.scaffold(workspace, "ios", title, "")
    dart = workspace.read_file("android", "lib/main.dart")
    assert "Adib\\'s" in dart and "\\$value" in dart and "\\n" in dart
    line = next(line for line in workspace.read_file("android", "pubspec.yaml").splitlines() if line.startswith("description:"))
    assert json.loads(line.split(":", 1)[1].strip()).startswith(title)
    swift_file = next(file.path for file in workspace.list_files("ios") if file.path.endswith("ContentView.swift"))
    swift = workspace.read_file("ios", swift_file)
    assert '\\"App\\"' in swift and "\\n" in swift and "\\\\test" in swift


@pytest.mark.parametrize("title", ["বাংলা অ্যাপ", "123 App", "😀"])
def test_flutter_package_names_stay_valid_ascii(tmp_path, title):
    import re
    workspace = WorkspaceManager(tmp_path)
    AndroidBuilder.scaffold(workspace, "app", title, "")
    name = workspace.read_file("app", "pubspec.yaml").splitlines()[0].split(":", 1)[1].strip()
    assert re.fullmatch(r"[a-z][a-z0-9_]*", name)


def test_tool_presence_cannot_label_unowned_windows_wsl_route_ready(monkeypatch):
    import os
    monkeypatch.setattr("adix.builders.ios.shutil.which", lambda name: "fixture-tool")
    monkeypatch.setenv("APPLE_DEVELOPER_TEAM_ID", "fixture-team")
    result = IOSBuilder.preflight()
    assert result["ready"] is (os.name != "nt")
    if os.name == "nt":
        assert "unavailable" in result["summary"]
