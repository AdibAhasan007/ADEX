import pytest

from adix.builders import AndroidBuilder, GameBuilder, IOSBuilder, WebBuilder
from adix.store import Store
from adix.tasks import mobile_worker
from adix.tasks.runner import TaskRunner
from adix.workspace.manager import WorkspaceManager


@pytest.fixture
def runner(tmp_path):
    return TaskRunner(Store(tmp_path / "state.db"), WorkspaceManager(tmp_path / "workspace"))


@pytest.mark.anyio
@pytest.mark.parametrize(("title", "expected"), [
    ("Build Android application", "android"), ("Build iOS application", "ios"),
    ("Create SwiftUI app", "ios"), ("Build Python data utility", "python"),
])
async def test_task_selects_named_platform_not_ui_substring(runner, monkeypatch, title, expected):
    for target, builder in (("android", AndroidBuilder), ("ios", IOSBuilder), ("game", GameBuilder), ("web", WebBuilder)):
        monkeypatch.setattr(builder, "scaffold", lambda *_args, target=target, **_kwargs: [target])

    async def python(*_args):
        return ["python"]

    async def mobile(_root, _project, target, _phase, _title):
        WorkspaceManager(_root).write_file(_project, target, f"bounded {target} fixture")
        return [target]

    monkeypatch.setattr("adix.tasks.runner.run_mobile_worker", mobile)
    monkeypatch.setattr(runner, "_generate_python_project", python)
    assert await runner._generate_project_files("fixture", title) == [expected]


@pytest.mark.anyio
async def test_unknown_or_empty_project_cannot_be_verified(runner):
    runner.workspace.write_file("unknown", "notes.txt", "unfinished project")
    assert (await runner._verify_project("unknown"))[0] is False


@pytest.mark.anyio
@pytest.mark.parametrize("target", ["android", "ios"])
async def test_mobile_tool_failure_cannot_be_success(runner, monkeypatch, target):
    runner.workspace.write_file("mobile", "pubspec.yaml" if target == "android" else "Package.swift", "fixture")
    if target == "android":
        monkeypatch.setattr(AndroidBuilder, "analyze_project", lambda *_args: {"syntax_valid": True, "analysis_verdict": "structure only"})
        monkeypatch.setattr(AndroidBuilder, "build_apk", lambda *_args: {"status": "build_failed", "runtime_verification": "not run"})
    else:
        monkeypatch.setattr(IOSBuilder, "preflight", lambda: {"ready": False})
        monkeypatch.setattr(IOSBuilder, "analyze_package", lambda *_args: {"status": "compatible", "plugin_compatibility": "structure only"})
        monkeypatch.setattr(IOSBuilder, "build_package", lambda *_args: {"status": "build_failed", "runtime_verification": "not run"})

    async def fixture_worker(root, project, target, phase):
        return mobile_worker.execute(root, project, target, phase, "")

    monkeypatch.setattr("adix.tasks.runner.run_mobile_worker", fixture_worker)
    assert (await runner._verify_project("mobile"))[0] is False


@pytest.mark.anyio
async def test_unavailable_generation_never_completes_unrelated_template(runner, monkeypatch):
    import httpx

    async def unavailable(*_args, **_kwargs):
        raise httpx.ConnectError("fixture local model unavailable")

    monkeypatch.setattr(httpx.AsyncClient, "post", unavailable)
    with pytest.raises(RuntimeError, match="Local Python generation failed"):
        await runner._generate_python_project("diagnostic_source", "Create inventory reconciliation Python utility")
    assert not (runner.workspace.base_dir / "diagnostic_source" / "main.py").exists()
    assert runner.store.tasks() == []
