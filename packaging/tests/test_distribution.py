"""Source distribution checks without installers, downloads or user runtime access."""

import importlib.util
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def packager(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("adix_packager", ROOT / "packaging/build_installer.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name, value in {
        "WORKSPACE_ROOT": tmp_path,
        "FRONTEND_DIR": tmp_path / "frontend",
        "BACKEND_DIR": tmp_path / "backend",
        "DIST_DIR": tmp_path / "dist",
        "STAGE_DIR": tmp_path / "dist" / "ADIX-v0.3.0",
    }.items():
        monkeypatch.setattr(module, name, value)
    files = (
        "Start-ADIX.cmd", "README.md", "Documatiation.md", "scripts/setup.ps1",
        "scripts/start.ps1", "scripts/run.py", "scripts/_adix_source.py",
        "backend/adix/__init__.py", "backend/pyproject.toml", "backend/requirements-lock.txt",
        "backend/requirements-browser-lock.txt", "backend/requirements-owner-lock.txt",
        "frontend/dist/index.html", "frontend/src/main.tsx", "frontend/public/icon.svg",
        "frontend/scripts/copy-pdf-assets.mjs", "frontend/tests/setup.ts",
        "frontend/package.json", "frontend/package-lock.json", "frontend/index.html",
        "frontend/tsconfig.json", "frontend/vite.config.ts", "docs/BENGALI-VOICE-AUDITION.md",
        "adix-installer-manifest.json", "scripts/adix-bootstrapper.ps1",
        "Voice/requirements-lock.txt", ".venv/pyvenv.cfg", "frontend/node_modules/private.txt",
        "Voice/vendor/descriptinc-audiotools-348ebf2/setup.py",
        "Voice/vendor/descriptinc-audiotools-348ebf2/audiotools/__init__.py",
        "Voice/vendor/huggingface-parler-tts-d108732/setup.py",
        "Voice/vendor/huggingface-parler-tts-d108732/parler_tts/__init__.py",
        "Voice/vendor/huggingface-parler-tts-d108732/__pycache__/private.pyc",
        "Voice/model.safetensors", "Voice/.venv/pyvenv.cfg", "Voice/previews/private.wav",
        "backend/adix_backend.egg-info/PKG-INFO", "backend/.ruff_cache/cache",
    )
    for relative in files:
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        content = (
            "runtime\\python\\python.exe\n.venv\\Scripts\\python.exe\n"
            if relative == "scripts/start.ps1"
            else "fixture"
        )
        target.write_text(content, encoding="utf-8")
    return module


def test_staged_source_can_restore_and_rebuild_without_developer_environment(packager):
    assert packager.stage_distribution()
    stage = packager.STAGE_DIR
    for relative in (
        "frontend/package-lock.json", "frontend/src/main.tsx",
        "frontend/scripts/copy-pdf-assets.mjs", "frontend/tests/setup.ts",
        "backend/adix/__init__.py", "backend/pyproject.toml",
        "backend/requirements-browser-lock.txt", "backend/requirements-owner-lock.txt",
        "scripts/setup.ps1", "docs/BENGALI-VOICE-AUDITION.md",
        "scripts/adix-bootstrapper.ps1", "adix-installer-manifest.json",
        "Voice/requirements-lock.txt", "INSTALL.md",
        "Voice/vendor/descriptinc-audiotools-348ebf2/audiotools/__init__.py",
        "Voice/vendor/huggingface-parler-tts-d108732/parler_tts/__init__.py",
    ):
        assert (stage / relative).is_file(), relative
    for relative in (
        ".venv", "frontend/node_modules", "backend/adix_backend.egg-info", "backend/.ruff_cache",
        "Voice/model.safetensors", "Voice/.venv", "Voice/previews",
        "Voice/vendor/huggingface-parler-tts-d108732/__pycache__",
    ):
        assert not (stage / relative).exists(), relative


def test_stage_rejects_path_outside_distribution_before_deleting(packager, tmp_path, monkeypatch):
    outside = tmp_path / "keep"
    outside.mkdir()
    marker = outside / "important.txt"
    marker.write_text("preserve", encoding="utf-8")
    monkeypatch.setattr(packager, "STAGE_DIR", outside)
    with pytest.raises(ValueError):
        packager.stage_distribution()
    assert marker.read_text(encoding="utf-8") == "preserve"


def test_installer_failure_is_pipeline_failure(packager, monkeypatch):
    for name in ("check_prerequisites", "build_frontend", "stage_distribution"):
        monkeypatch.setattr(packager, name, lambda: True)
    monkeypatch.setattr(packager, "create_portable_zip", lambda: Path("fixture.zip"))
    monkeypatch.setattr(packager, "compile_inno_setup", lambda: False)
    monkeypatch.setattr(sys, "argv", ["build_installer.py"])
    assert packager.main() == 1


def test_zip_only_explicitly_skips_installer(packager, monkeypatch):
    for name in ("check_prerequisites", "build_frontend", "stage_distribution"):
        monkeypatch.setattr(packager, name, lambda: True)
    monkeypatch.setattr(packager, "create_portable_zip", lambda: Path("fixture.zip"))
    monkeypatch.setattr(packager, "compile_inno_setup", lambda: pytest.fail("installer was invoked"))
    monkeypatch.setattr(sys, "argv", ["build_installer.py", "--zip-only"])
    assert packager.main() == 0


@pytest.mark.parametrize("name", ["setup-local-ai.py", "setup-speech.py", "setup-selected-voices.py"])
def test_setup_help_resolves_relocated_source_without_downloads(name, tmp_path):
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / name), "--help"],
        cwd=tmp_path, capture_output=True, text=True, timeout=20, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "usage:" in result.stdout


def test_required_startup_and_document_packages_are_declared_and_locked():
    project = tomllib.loads((ROOT / "backend/pyproject.toml").read_text(encoding="utf-8"))
    dependencies = {
        canonicalize_name(Requirement(item).name): Requirement(item)
        for item in project["project"]["dependencies"]
    }
    locked = dict(
        line.split("==", 1)
        for line in (ROOT / "backend/requirements-lock.txt").read_text(encoding="utf-8").splitlines()
        if "==" in line
    )
    locked = {canonicalize_name(name): version for name, version in locked.items()}
    for name in ("numpy", "python-multipart", "openai", "anthropic", "pillow", "pypdf"):
        assert name in dependencies, name
        assert locked[name] in dependencies[name].specifier, name


def test_voice_lock_can_restore_from_a_relocated_source_checkout():
    requirements = (ROOT / "Voice/requirements-lock.txt").read_text(encoding="utf-8")
    assert "file:///" not in requirements
    for source in (
        "./Voice/vendor/descriptinc-audiotools-348ebf2",
        "./Voice/vendor/huggingface-parler-tts-d108732",
    ):
        assert source in requirements
        assert (ROOT / source / "setup.py").is_file()
    assert "--extra-index-url https://download.pytorch.org/whl/cu124" in requirements


def test_used_browser_automation_has_an_explicit_locked_optional_dependency():
    project = tomllib.loads((ROOT / "backend/pyproject.toml").read_text(encoding="utf-8"))
    requirement = Requirement(project["project"]["optional-dependencies"]["browser"][0])
    assert requirement.name == "playwright"
    locked = dict(
        line.split("==", 1)
        for line in (ROOT / "backend/requirements-browser-lock.txt").read_text(encoding="utf-8").splitlines()
        if "==" in line and not line.startswith("#")
    )
    assert locked["playwright"] in requirement.specifier
    assert "pyee" in locked and "greenlet" in locked


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell prerequisites")
@pytest.mark.parametrize(
    ("python_version", "bits", "node_version", "expected"),
    [("3,11,9", 64, "v22.12.0", 1), ("3,12,0", 32, "v22.12.0", 1),
     ("3,12,0", 64, "v22.11.0", 1), ("3,12,0", 64, "v22.12.0", 0)],
)
def test_setup_checks_versions_without_installing(python_version, bits, node_version, expected):
    script = str(ROOT / "scripts/setup.ps1").replace("'", "''")
    # -CheckOnly must stop before venv/pip/npm writes. Mock only version-query executables.
    command = (
        "$global:LASTEXITCODE=0; "
        "function python { '{\"version\":[" + python_version + "],\"bits\":" + str(bits) + "}' }; "
        "function node { '" + node_version + "' }; function npm.cmd {}; "
        "& '" + script + "' -CheckOnly"
    )
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", command],
        capture_output=True, text=True, timeout=20, check=False,
    )
    assert result.returncode == expected, result.stdout + result.stderr


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell setup")
def test_setup_does_not_claim_ready_or_build_frontend_when_python_dependencies_conflict():
    script = str(ROOT / "scripts/setup.ps1").replace("'", "''")
    command = (
        "$global:LASTEXITCODE=0; "
        "function global:python { '{\"version\":[3,12,0],\"bits\":64}' }; "
        "function global:node { 'v22.12.0' }; "
        "function global:npm.cmd { throw 'Unexpected frontend install' }; "
        "function global:.venv/Scripts/python.exe { "
        "if ($args[-1] -eq 'check') { $global:LASTEXITCODE=1; 'Fixture dependency conflict' } "
        "else { $global:LASTEXITCODE=0 } }; "
        "& '" + script + "'"
    )
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", command],
        capture_output=True, text=True, timeout=20, check=False,
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert "Python dependencies conflict" in output
    assert "Unexpected frontend install" not in output
    assert "ADIX source dependencies and UI build are ready" not in output


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell setup")
def test_optional_browser_setup_installs_packages_without_downloading_a_browser():
    script = str(ROOT / "scripts/setup.ps1").replace("'", "''")
    command = (
        "$global:LASTEXITCODE=0; "
        "function global:python { '{\"version\":[3,12,0],\"bits\":64}' }; "
        "function global:node { 'v22.12.0' }; "
        "function global:npm.cmd { $global:LASTEXITCODE=0 }; "
        "function global:.venv/Scripts/python.exe { "
        "if ($args[1] -eq 'playwright') { throw 'Unexpected browser download' }; "
        "Write-Output ('Fixture Python call: ' + ($args -join ' ')); $global:LASTEXITCODE=0 }; "
        "& '" + script + "' -BrowserPackages"
    )
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", command],
        capture_output=True, text=True, timeout=20, check=False,
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "Fixture Python call: -m pip install -r backend/requirements-browser-lock.txt" in output
    assert "Chromium is not downloaded or verified" in output
    assert "Unexpected browser download" not in output


def test_installer_release_artifacts_integrity_and_hygiene():
    dist_dir = ROOT / "dist"
    stage_dir = dist_dir / "ADIX-v0.3.0"
    installer_exe = dist_dir / "ADIX-Setup-0.3.0.exe"
    zip_pkg = dist_dir / "ADIX-v0.3.0-Windows-x64.zip"

    # Both production artifacts must exist and have non-trivial size
    assert installer_exe.is_file()
    assert installer_exe.stat().st_size > 5 * 1024 * 1024  # > 5 MB
    assert zip_pkg.is_file()
    assert zip_pkg.stat().st_size > 10 * 1024 * 1024  # > 10 MB

    # Stage dir must bundle adix-desktop.exe and Start-ADIX.cmd
    assert (stage_dir / "adix-desktop.exe").is_file()
    assert (stage_dir / "Start-ADIX.cmd").is_file()
    assert (stage_dir / "frontend/dist/index.html").is_file()

    # Zero developer venv, node_modules, or private owner profiles in stage
    assert not (stage_dir / ".venv").exists()
    assert not (stage_dir / "frontend/node_modules").exists()
    assert not (stage_dir / "owner_profile.enc").exists()


def test_portable_manifest_and_launcher_staged(packager):
    assert packager.stage_distribution()
    stage = packager.STAGE_DIR

    portable_cmd = stage / "Start-ADIX-Portable.cmd"
    assert portable_cmd.is_file()
    cmd_text = portable_cmd.read_text(encoding="utf-8")
    assert "runtime\\python\\python.exe" in cmd_text
    assert ".venv\\Scripts\\python.exe" in cmd_text
    assert "scripts\\run.py" in cmd_text
    start_script = (stage / "scripts/start.ps1").read_text(encoding="utf-8")
    assert "runtime\\python\\python.exe" in start_script
    assert ".venv\\Scripts\\python.exe" in start_script
    setup_script = (ROOT / "packaging/adix_setup.iss").read_text(encoding="utf-8")
    assert 'Description: "Install the private ADIX runtime' in setup_script
    core_run = next(
        line for line in setup_script.splitlines()
        if 'Description: "Install the private ADIX runtime' in line
    )
    assert "skipifsilent" not in core_run

    manifest = stage / "package-manifest.json"
    assert manifest.is_file()
    import json
    data = json.loads(manifest.read_text(encoding="utf-8"))
    assert data["schema_version"] == 1
    assert data["version"] == "0.3.0"
    assert "Start-ADIX-Portable.cmd" in data["launchers"]
    assert data["installer"]["manifest"] == "adix-installer-manifest.json"
    assert data["installer"]["bootstrapper"] == "scripts/adix-bootstrapper.ps1"
    assert data["installer"]["local_ai_setup"] == "optional-task"
