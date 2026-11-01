import os
import shutil
import subprocess
import sys
import urllib.request
import json
from pathlib import Path
from typing import Any, Dict, List


def check_command_version(cmd: List[str]) -> str | None:
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout:
            lines = proc.stdout.strip().splitlines()
            return lines[0].strip() if lines else "Installed"
    except Exception:
        pass
    return None


def get_tesseract_info() -> Dict[str, Any]:
    candidates = [
        "tesseract",
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Tesseract-OCR" / "tesseract.exe"),
    ]
    tess_path = None
    for cand in candidates:
        if shutil.which(cand) or Path(cand).is_file():
            tess_path = cand
            break

    if not tess_path:
        return {
            "name": "Tesseract OCR",
            "installed": False,
            "version": None,
            "path": None,
            "languages": [],
            "required_for": "Scanned document text extraction (English & Bengali)",
            "setup_instructions": "Install via 'winget install UB-Mannheim.TesseractOCR' or download from UB Mannheim GitHub.",
        }

    version = check_command_version([tess_path, "--version"])
    langs: List[str] = []
    try:
        proc = subprocess.run(
            [tess_path, "--list-langs"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
            check=False,
        )
        if proc.returncode == 0:
            lines = proc.stdout.strip().splitlines()
            langs = [line.strip() for line in lines[1:] if line.strip()]
    except Exception:
        pass

    return {
        "name": "Tesseract OCR",
        "installed": True,
        "version": version or "v5.x",
        "path": str(tess_path),
        "languages": langs,
        "has_bengali": "ben" in langs or "script/Bengali" in langs or "script\\Bengali" in langs,
        "has_english": "eng" in langs,
        "required_for": "Scanned document text extraction (English & Bengali)",
        "setup_instructions": "Installed and operational.",
    }


def get_ollama_info() -> Dict[str, Any]:
    url = "http://127.0.0.1:11434/api/tags"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ADIX/0.3.0"})
        with urllib.request.urlopen(req, timeout=2) as response:
            if response.status == 200:
                data = json.loads(response.read().decode("utf-8"))
                models = [m.get("name", "") for m in data.get("models", [])]
                has_vision = any("vision" in m.lower() for m in models)
                has_code = any("qwen" in m.lower() or "coder" in m.lower() or "llama" in m.lower() for m in models)
                return {
                    "name": "Ollama Service",
                    "installed": True,
                    "running": True,
                    "version": "Online",
                    "models": models,
                    "has_vision_model": has_vision,
                    "has_code_model": has_code,
                    "required_for": "Local Multimodal Vision & Autonomous Code Generation",
                    "setup_instructions": "Running at 127.0.0.1:11434.",
                }
    except Exception:
        pass

    return {
        "name": "Ollama Service",
        "installed": shutil.which("ollama") is not None,
        "running": False,
        "version": None,
        "models": [],
        "has_vision_model": False,
        "has_code_model": False,
        "required_for": "Local Multimodal Vision & Autonomous Code Generation",
        "setup_instructions": "Start Ollama with 'ollama serve' and pull 'qwen2.5:latest' and 'llama3.2-vision:latest'.",
    }


def get_flutter_info() -> Dict[str, Any]:
    flutter_cmd = shutil.which("flutter") or shutil.which("flutter.bat") or (
        r"C:\src\flutter\bin\flutter.bat" if Path(r"C:\src\flutter\bin\flutter.bat").is_file() else None
    )
    if flutter_cmd:
        version = check_command_version([str(flutter_cmd), "--version"])
        return {
            "name": "Flutter SDK",
            "installed": True,
            "version": version or "Installed",
            "path": str(flutter_cmd),
            "required_for": "Native Android APK & cross-platform mobile compilation",
            "setup_instructions": "Installed and operational.",
        }
    return {
        "name": "Flutter SDK",
        "installed": False,
        "version": None,
        "path": None,
        "required_for": "Native Android APK compilation",
        "setup_instructions": "Install Flutter SDK from https://docs.flutter.dev/get-started/install/windows",
    }


def get_ffmpeg_info() -> Dict[str, Any]:
    ffmpeg_cmd = shutil.which("ffmpeg")
    if ffmpeg_cmd:
        version = check_command_version([ffmpeg_cmd, "-version"])
        return {
            "name": "FFmpeg Toolchain",
            "installed": True,
            "version": version or "Installed",
            "path": ffmpeg_cmd,
            "required_for": "Audio and video trimming, format conversion, and streaming",
            "setup_instructions": "Installed and operational.",
        }
    return {
        "name": "FFmpeg Toolchain",
        "installed": False,
        "version": None,
        "path": None,
        "required_for": "Audio/video transformation",
        "setup_instructions": "Install via 'winget install Gyan.FFmpeg'.",
    }


def get_rust_info() -> Dict[str, Any]:
    cargo_cmd = shutil.which("cargo")
    if cargo_cmd:
        version = check_command_version([cargo_cmd, "--version"])
        return {
            "name": "Rust & Cargo",
            "installed": True,
            "version": version or "Installed",
            "path": cargo_cmd,
            "required_for": "Compiling native Windows Tauri desktop client",
            "setup_instructions": "Installed and operational.",
        }
    return {
        "name": "Rust & Cargo",
        "installed": False,
        "version": None,
        "path": None,
        "required_for": "Desktop Tauri compilation",
        "setup_instructions": "Install via 'rustup-init.exe' from https://rustup.rs",
    }


def get_inno_setup_info() -> Dict[str, Any]:
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        "ISCC.exe",
        str(Path(local_app_data) / "Programs" / "Inno Setup 6" / "ISCC.exe"),
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
    ]
    iscc_path = None
    for cand in candidates:
        if shutil.which(cand) or Path(cand).is_file():
            iscc_path = cand
            break

    if iscc_path:
        return {
            "name": "Inno Setup Compiler",
            "installed": True,
            "path": str(iscc_path),
            "required_for": "Standalone Windows EXE Setup creation",
            "setup_instructions": "Installed and operational.",
        }
    return {
        "name": "Inno Setup Compiler",
        "installed": False,
        "path": None,
        "required_for": "Compiling ADIX-Setup.exe installer",
        "setup_instructions": "Download Inno Setup 6 from https://jrsoftware.org/isdl.php to build .exe installers.",
    }


def get_java_info() -> Dict[str, Any]:
    java_cmd = shutil.which("java")
    java_home = os.environ.get("JAVA_HOME")
    if not java_home:
        for cand in [
            r"C:\Program Files\JetBrains\PyCharm 2025.3\jbr",
            r"C:\Program Files\JetBrains\PyCharm 2025.2.4\jbr",
            r"C:\Program Files\Android\Android Studio\jbr",
            r"C:\Program Files\Java\jdk-21",
            r"C:\Program Files\Java\jdk-17",
        ]:
            if (Path(cand) / "bin" / "java.exe").is_file():
                java_home = cand
                if not java_cmd:
                    java_cmd = str(Path(cand) / "bin" / "java.exe")
                break

    if java_cmd:
        version = check_command_version([java_cmd, "-version"])
        return {
            "name": "Java Development Kit (JDK)",
            "installed": True,
            "version": version or "OpenJDK",
            "path": java_cmd,
            "java_home": java_home,
            "required_for": "Android Gradle builds and APK compilation",
            "setup_instructions": "Installed and operational.",
        }
    return {
        "name": "Java Development Kit (JDK)",
        "installed": False,
        "version": None,
        "path": None,
        "required_for": "Android APK compilation",
        "setup_instructions": "Install OpenJDK 17 or 21 from https://adoptium.net",
    }


def get_android_sdk_info() -> Dict[str, Any]:
    sdk_path = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    if not sdk_path:
        candidate = Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk"
        if candidate.is_dir():
            sdk_path = str(candidate)

    if sdk_path and Path(sdk_path).is_dir():
        return {
            "name": "Android SDK",
            "installed": True,
            "path": sdk_path,
            "version": "Android SDK 36",
            "required_for": "Android app builds and device testing",
            "setup_instructions": "Installed and operational.",
        }
    return {
        "name": "Android SDK",
        "installed": False,
        "path": None,
        "version": None,
        "required_for": "Android app builds",
        "setup_instructions": "Install Android Studio or cmdline-tools.",
    }


def inspect_all_dependencies() -> Dict[str, Any]:
    return {
        "python": {
            "name": "Python Runtime",
            "installed": True,
            "version": sys.version.split()[0],
            "executable": sys.executable,
            "required_for": "Core backend, FastAPI, PyTorch, speech engines",
            "setup_instructions": "Active virtual environment.",
        },
        "rust": get_rust_info(),
        "tesseract": get_tesseract_info(),
        "ollama": get_ollama_info(),
        "ffmpeg": get_ffmpeg_info(),
        "flutter": get_flutter_info(),
        "java": get_java_info(),
        "android_sdk": get_android_sdk_info(),
        "inno_setup": get_inno_setup_info(),
    }
