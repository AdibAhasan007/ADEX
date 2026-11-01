import argparse
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIR = WORKSPACE_ROOT / "frontend"
BACKEND_DIR = WORKSPACE_ROOT / "backend"
DIST_DIR = WORKSPACE_ROOT / "dist"
STAGE_DIR = DIST_DIR / "ADIX-v0.3.0"
VERSION = "0.3.0"


def log(msg: str) -> None:
    print(f"[ADIX-PACKAGER] {msg}")


def check_prerequisites() -> bool:
    log("Checking packaging prerequisites...")
    if not (WORKSPACE_ROOT / "Start-ADIX.cmd").is_file():
        log("Error: Start-ADIX.cmd not found in workspace root.")
        return False
    if not BACKEND_DIR.is_dir():
        log("Error: backend directory not found.")
        return False
    if not FRONTEND_DIR.is_dir():
        log("Error: frontend directory not found.")
        return False
    for relative in (
        "scripts/setup.ps1", "scripts/start.ps1", "scripts/run.py",
        "scripts/adix-bootstrapper.ps1", "adix-installer-manifest.json",
        "backend/pyproject.toml", "backend/requirements-lock.txt", "backend/requirements-browser-lock.txt", "backend/requirements-owner-lock.txt",
        "frontend/package.json", "frontend/package-lock.json",
        "frontend/tsconfig.json", "frontend/vite.config.ts", "frontend/index.html",
    ):
        if not (WORKSPACE_ROOT / relative).is_file():
            log(f"Error: required source distribution file is missing: {relative}")
            return False
    for relative in ("frontend/src", "frontend/scripts", "frontend/public", "frontend/tests"):
        if not (WORKSPACE_ROOT / relative).is_dir():
            log(f"Error: required frontend build directory is missing: {relative}")
            return False
    return True


def build_frontend() -> bool:
    log("Building frontend production bundle (Vite + TypeScript)...")
    npm_cmd = "npm.cmd" if sys.platform == "win32" else "npm"
    cmd = [npm_cmd, "--prefix", str(FRONTEND_DIR), "run", "build"]
    res = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if res.returncode != 0:
        log(f"Frontend build failed:\n{res.stdout}\n{res.stderr}")
        return False
    log("Frontend built successfully in frontend/dist.")
    return True


def stage_distribution() -> bool:
    # Validate absolute targets before recursive cleanup, including junction/symlink resolution.
    distribution = (WORKSPACE_ROOT.resolve() / "dist").resolve()
    target = STAGE_DIR.resolve()
    if (
        DIST_DIR.resolve() != distribution
        or target.parent != distribution
        or target.name != f"ADIX-v{VERSION}"
    ):
        raise ValueError("Refusing to replace a staging directory outside this workspace's dist folder.")
    log(f"Staging distribution in {STAGE_DIR}...")
    if STAGE_DIR.exists():
        shutil.rmtree(STAGE_DIR)
    STAGE_DIR.mkdir(parents=True, exist_ok=True)

    # Include the source and npm manifests needed by setup.ps1, as well as the built UI.
    for directory in ("dist", "src", "public", "scripts", "tests"):
        shutil.copytree(
            FRONTEND_DIR / directory,
            STAGE_DIR / "frontend" / directory,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "node_modules", ".vite"),
        )
    for filename in ("package.json", "package-lock.json", "tsconfig.json", "vite.config.ts", "index.html"):
        shutil.copy(FRONTEND_DIR / filename, STAGE_DIR / "frontend" / filename)

    # Never copy a developer venv or its stale, absolute editable-install metadata.
    shutil.copytree(
        BACKEND_DIR / "adix",
        STAGE_DIR / "backend" / "adix",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache"),
    )
    for filename in ("pyproject.toml", "requirements-lock.txt", "requirements-browser-lock.txt", "requirements-owner-lock.txt"):
        shutil.copy(BACKEND_DIR / filename, STAGE_DIR / "backend" / filename)

    # 3. Copy scripts and launcher
    shutil.copy(WORKSPACE_ROOT / "Start-ADIX.cmd", STAGE_DIR / "Start-ADIX.cmd")
    (STAGE_DIR / "Start-ADIX-Portable.cmd").write_text(
        "@echo off\r\n"
        "setlocal\r\n"
        "set \"DIR=%~dp0\"\r\n"
        "if exist \"%DIR%runtime\\python\\python.exe\" (\r\n"
        "    set \"PYTHON_EXE=%DIR%runtime\\python\\python.exe\"\r\n"
        ") else if exist \"%DIR%.venv\\Scripts\\python.exe\" (\r\n"
        "    set \"PYTHON_EXE=%DIR%.venv\\Scripts\\python.exe\"\r\n"
        ") else (\r\n"
        "    set \"PYTHON_EXE=python\"\r\n"
        ")\r\n"
        "\"%PYTHON_EXE%\" \"%DIR%scripts\\run.py\" %*\r\n",
        encoding="utf-8",
    )
    (STAGE_DIR / "package-manifest.json").write_text(
        json.dumps({
            "schema_version": 1,
            "app_name": "ADIX",
            "version": VERSION,
            "platform": "windows-x64",
            "launchers": ["Start-ADIX.cmd", "Start-ADIX-Portable.cmd"],
            "runtime_ladder": [
                "runtime/python/python.exe",
                ".venv/Scripts/python.exe",
                "python",
            ],
            "installer": {
                "manifest": "adix-installer-manifest.json",
                "bootstrapper": "scripts/adix-bootstrapper.ps1",
                "local_ai_setup": "optional-task",
            },
        }, indent=2),
        encoding="utf-8",
    )
    for candidate in (
        WORKSPACE_ROOT / "desktop" / "target" / "release" / "adix-desktop.exe",
        WORKSPACE_ROOT / "desktop" / "target" / "debug" / "adix-desktop.exe",
    ):
        if candidate.is_file():
            shutil.copy(candidate, STAGE_DIR / "adix-desktop.exe")
            log(f"Bundled native desktop host: {candidate.name}")
            break
    shutil.copytree(
        WORKSPACE_ROOT / "scripts",
        STAGE_DIR / "scripts",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    for filename in ("adix-installer-manifest.json",):
        source = WORKSPACE_ROOT / filename
        if source.is_file():
            shutil.copy(source, STAGE_DIR / filename)
    shutil.copy(WORKSPACE_ROOT / "README.md", STAGE_DIR / "README.md")
    if (WORKSPACE_ROOT / "Documatiation.md").is_file():
        shutil.copy(WORKSPACE_ROOT / "Documatiation.md", STAGE_DIR / "Documatiation.md")
    if (WORKSPACE_ROOT / "docs").is_dir():
        shutil.copytree(WORKSPACE_ROOT / "docs", STAGE_DIR / "docs")
    voice_requirements = WORKSPACE_ROOT / "Voice" / "requirements-lock.txt"
    if voice_requirements.is_file():
        (STAGE_DIR / "Voice").mkdir()
        shutil.copy(voice_requirements, STAGE_DIR / "Voice" / "requirements-lock.txt")
        # These reviewed source snapshots are dependencies, not model/private data.
        # Their local paths in the Voice lock must remain usable after relocation.
        for source in ("descriptinc-audiotools-348ebf2", "huggingface-parler-tts-d108732"):
            vendor = WORKSPACE_ROOT / "Voice" / "vendor" / source
            if not (vendor / "setup.py").is_file():
                raise FileNotFoundError(f"Pinned Voice source snapshot is missing: {vendor}")
            shutil.copytree(
                vendor, STAGE_DIR / "Voice" / "vendor" / source,
                ignore=shutil.ignore_patterns(
                    "__pycache__", "*.pyc", ".git", ".venv", "*.egg-info",
                    "build", "dist", ".pytest_cache", ".ruff_cache",
                ),
            )
    (STAGE_DIR / "INSTALL.md").write_text(
        "# ADIX Windows source distribution\n\n"
        "The installer downloads a pinned private 64-bit Python runtime and restores "
        "the locked backend dependencies. Node.js is not required on an installed copy "
        "because the frontend is already built into the payload.\n\n"
        "The optional adaptive local-AI setup can inspect this PC without changes:\n\n"
        "```powershell\n"
        "powershell -NoProfile -ExecutionPolicy Bypass -File scripts/adix-bootstrapper.ps1 -CheckOnly\n"
        "```\n\n"
        "To install the pinned Ollama runtime and the hardware-approved local model, run "
        "`scripts/adix-bootstrapper.ps1 -Install -InstallModel`. The setup uses HTTPS, "
        "resumable downloads, SHA-256 verification, safe extraction, and never enables "
        "cloud fallback. Do not select this component on a machine that does not meet the "
        "reported recommendation.\n\n"
        "For source development only, open PowerShell in this folder and explicitly "
        "restore dependencies (internet downloads):\n\n"
        "```powershell\n"
        "powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1\n"
        "```\n\n"
        "Then run Start-ADIX.cmd. To check prerequisites without changes, add -CheckOnly to setup.ps1.\n\n"
        "AI models, pinned speech assets, and the separate Voice runtime require the explicit setup "
        "steps in README.md and docs/BENGALI-VOICE-AUDITION.md. No models, credentials, runtime data, "
        "or voice profiles are bundled. Owner voice enrollment and hardware acceptance remain separate. "
        "Installing these source files does not enable login startup or establish microphone readiness.\n\n"
        "Pinned owner-model setup is separate. The default `scripts/setup-owner-model.py` only checks. "
        "Explicit `--install-runtime --download` installs its two pinned packages and the pinned "
        "26.5 MB speaker model. This does not enroll the owner, grant calibration acceptance, "
        "open microphone capture or unlock command intake. See docs/OWNER-MODEL-CONTRACT.md.\n\n"
        "On-demand static career HTML extraction does not need Chromium; it rejects internal targets "
        "and does not execute page scripts. JavaScript-only/compressed pages are unsupported. "
        "Future browser automation adapters may require the optional locked Playwright packages. "
        "Use `scripts/setup.ps1 -BrowserPackages` to explicitly restore those packages. "
        "It does not download a browser. To explicitly download Chromium separately, run "
        "`.venv/Scripts/python.exe -m playwright install chromium`. Browser execution and live "
        "page extraction need separate acceptance; no background monitoring or auto-apply is enabled.\n",
        encoding="utf-8",
    )

    log("Distribution staged successfully.")
    return True


def create_portable_zip() -> Path:
    zip_path = DIST_DIR / f"ADIX-v{VERSION}-Windows-x64.zip"
    log(f"Creating source distribution zip at {zip_path}...")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(STAGE_DIR):
            for file in files:
                abs_file = Path(root) / file
                rel_path = abs_file.relative_to(DIST_DIR)
                zf.write(abs_file, arcname=str(rel_path))
    size_mb = zip_path.stat().st_size / (1024 * 1024)
    log(f"Source distribution created: {zip_path.name} ({size_mb:.2f} MB)")
    return zip_path


def compile_inno_setup() -> bool:
    iss_file = WORKSPACE_ROOT / "packaging" / "adix_setup.iss"
    if not iss_file.is_file():
        log(f"Error: Inno Setup script {iss_file} not found.")
        return False

    # Look for ISCC.exe
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    iscc_candidates = [
        "ISCC.exe",
        str(Path(local_app_data) / "Programs" / "Inno Setup 6" / "ISCC.exe"),
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
    ]
    iscc_path = None
    for cand in iscc_candidates:
        if shutil.which(cand) or Path(cand).is_file():
            iscc_path = cand
            break

    if not iscc_path:
        log("Inno Setup compiler (ISCC.exe) not found on system PATH or standard folders.")
        log("To compile the native Windows installer exe:")
        log("  1. Install Inno Setup 6 from https://jrsoftware.org/isdl.php")
        log(f'  2. Run: "C:\\Program Files (x86)\\Inno Setup 6\\ISCC.exe" "{iss_file}"')
        return False

    log(f"Compiling Inno Setup installer using {iscc_path}...")
    res = subprocess.run([iscc_path, str(iss_file)], check=False, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode == 0:
        log(f"Windows installer compiled successfully: dist/ADIX-Setup-{VERSION}.exe")
        return True
    else:
        log(f"Inno Setup compilation output:\n{res.stdout}\n{res.stderr}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Build ADIX's prerequisite-dependent Windows source distribution.")
    parser.add_argument("--zip-only", action="store_true", help="Build only the source ZIP; do not require Inno Setup.")
    args = parser.parse_args()
    log(f"Starting ADIX v{VERSION} Packaging Pipeline")
    if not check_prerequisites():
        return 1

    if not build_frontend():
        return 1

    if not stage_distribution():
        return 1

    create_portable_zip()
    if not args.zip_only and not compile_inno_setup():
        log("Installer was not built. Source ZIP exists; use --zip-only for a ZIP-only build.")
        return 1
    log("ADIX packaging pipeline completed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
