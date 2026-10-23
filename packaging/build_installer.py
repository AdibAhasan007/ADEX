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
    return True


def build_frontend() -> bool:
    log("Building frontend production bundle (Vite + TypeScript)...")
    npm_cmd = "npm.cmd" if sys.platform == "win32" else "npm"
    cmd = [npm_cmd, "--prefix", str(FRONTEND_DIR), "run", "build"]
    res = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if res.returncode != 0:
        log(f"Frontend build failed:\n{res.stderr}")
        return False
    log("Frontend built successfully in frontend/dist.")
    return True


def stage_distribution() -> bool:
    log(f"Staging distribution in {STAGE_DIR}...")
    if STAGE_DIR.exists():
        shutil.rmtree(STAGE_DIR)
    STAGE_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Copy Frontend dist
    shutil.copytree(FRONTEND_DIR / "dist", STAGE_DIR / "frontend" / "dist")

    # 2. Copy Backend source
    shutil.copytree(
        BACKEND_DIR,
        STAGE_DIR / "backend",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache"),
    )

    # 3. Copy scripts and launcher
    shutil.copy(WORKSPACE_ROOT / "Start-ADIX.cmd", STAGE_DIR / "Start-ADIX.cmd")
    shutil.copytree(
        WORKSPACE_ROOT / "scripts",
        STAGE_DIR / "scripts",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    shutil.copy(WORKSPACE_ROOT / "README.md", STAGE_DIR / "README.md")
    if (WORKSPACE_ROOT / "Documatiation.md").is_file():
        shutil.copy(WORKSPACE_ROOT / "Documatiation.md", STAGE_DIR / "Documatiation.md")

    log("Distribution staged successfully.")
    return True


def create_portable_zip() -> Path:
    zip_path = DIST_DIR / f"ADIX-v{VERSION}-Windows-x64.zip"
    log(f"Creating portable distribution zip at {zip_path}...")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(STAGE_DIR):
            for file in files:
                abs_file = Path(root) / file
                rel_path = abs_file.relative_to(DIST_DIR)
                zf.write(abs_file, arcname=str(rel_path))
    size_mb = zip_path.stat().st_size / (1024 * 1024)
    log(f"Portable distribution created: {zip_path.name} ({size_mb:.2f} MB)")
    return zip_path


def compile_inno_setup() -> bool:
    iss_file = WORKSPACE_ROOT / "packaging" / "adix_setup.iss"
    if not iss_file.is_file():
        log(f"Error: Inno Setup script {iss_file} not found.")
        return False

    # Look for ISCC.exe
    iscc_candidates = [
        "ISCC.exe",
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
    res = subprocess.run([iscc_path, str(iss_file)], check=False, capture_output=True, text=True)
    if res.returncode == 0:
        log(f"Windows installer compiled successfully: dist/ADIX-Setup-{VERSION}.exe")
        return True
    else:
        log(f"Inno Setup compilation output:\n{res.stdout}\n{res.stderr}")
        return False


def main():
    log(f"Starting ADIX v{VERSION} Packaging Pipeline")
    if not check_prerequisites():
        sys.exit(1)

    if not build_frontend():
        sys.exit(1)

    if not stage_distribution():
        sys.exit(1)

    create_portable_zip()
    compile_inno_setup()
    log("ADIX packaging pipeline completed.")


if __name__ == "__main__":
    main()
