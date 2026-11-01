"""Verify the existing selected-voice lab runtime; explicitly restore its speech dependencies."""

import argparse
import json
import subprocess
import sys
import venv
from pathlib import Path

import _adix_source  # noqa: F401
from adix.speech.bengali import validate_assets
from adix.speech.profiles import runtime_ready, voice_root, worker_runtime


def restore_runtime(root: Path) -> Path:
    """Explicitly restore packages, using bundled sources without their remote Git deps.

    The lock is a complete package snapshot. --no-deps prevents the upstream Parler
    metadata from fetching an unpinned audiotools Git head over the bundled revision.
    pip check then rejects missing/incompatible dependencies rather than hiding them.
    No inference model is downloaded by this restore step.
    """
    requirements = root / "requirements-lock.txt"
    if not requirements.is_file():
        raise FileNotFoundError(f"Voice requirements-lock.txt is missing: {requirements}")
    for source in ("descriptinc-audiotools-348ebf2", "huggingface-parler-tts-d108732"):
        if not (root / "vendor" / source / "setup.py").is_file():
            raise FileNotFoundError(f"Pinned Voice source snapshot is missing: {source}")
    python = root / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    if not python.is_file():
        venv.EnvBuilder(with_pip=True).create(root / ".venv")
    commands = (
        # Python 3.12 venvs do not include setuptools; metadata preparation needs it
        # before pip processes the complete lock's local source directories.
        [str(python), "-m", "pip", "install", "--no-deps", "setuptools==78.1.0"],
        [str(python), "-m", "pip", "install", "--no-deps", "--no-build-isolation", "-r", str(requirements)],
        [str(python), "-m", "pip", "check"],
    )
    for command in commands:
        subprocess.run(command, cwd=root.parent, check=True)
    return python


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--install", action="store_true",
        help="Explicitly restore the complete isolated Voice package lock (internet package downloads; no models).",
    )
    args = parser.parse_args()
    root = voice_root()
    python = (
        root
        / ".venv"
        / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    )
    if args.install:
        python = restore_runtime(root)
    elif not python.is_file():
        raise SystemExit(
            "Voice runtime is missing. Use --install to explicitly restore its package lock; "
            "pinned model assets are a separate setup step in docs/BENGALI-VOICE-AUDITION.md."
        )
    if not runtime_ready() or not validate_assets():
        raise SystemExit(
            "Selected voice runtime or pinned Bengali assets are missing/changed. See docs/BENGALI-VOICE-AUDITION.md."
        )
    executable, environment = worker_runtime()
    # -S excludes global site-packages; all inference dependencies come from Voice/.venv.
    probe = subprocess.run(
        [
            executable,
            "-S",
            "-c",
            (
                "import json,torch,faster_whisper,kokoro_onnx,espeakng_loader; "
                "from parler_tts import ParlerTTSForConditionalGeneration; "
                "print(json.dumps({'cuda':torch.cuda.is_available(),'torch':torch.__version__}))"
            ),
        ],
        check=False,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=45,
    )
    if probe.returncode:
        raise SystemExit(
            "Isolated speech runtime import failed. Check Voice/requirements-lock.txt and package compatibility."
        )
    status = json.loads(probe.stdout.strip().splitlines()[-1])
    if not status["cuda"]:
        raise SystemExit("Selected Bengali synthesis requires the laptop's CUDA GPU.")
    status.update(selected={"male": ["Puck", "Tapan"], "female": ["Heart", "Rashmi"]})
    (root / "selected-runtime.json").write_text(
        json.dumps(status, indent=2), encoding="utf-8"
    )
    print(
        "Selected voice runtime verified: male Puck/Tapan; female Heart/Rashmi. Microphone remains off."
    )


if __name__ == "__main__":
    main()
