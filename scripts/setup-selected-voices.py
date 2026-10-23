"""Verify the existing selected-voice lab runtime; explicitly restore its speech dependencies."""

import argparse
import json
import subprocess
import sys

from adix.speech.bengali import validate_assets
from adix.speech.profiles import runtime_ready, voice_root, worker_runtime


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    root = voice_root()
    python = (
        root
        / ".venv"
        / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    )
    if not python.is_file():
        raise SystemExit(
            "Restore the isolated Voice runtime described in docs/BENGALI-VOICE-AUDITION.md first."
        )
    if args.install:
        subprocess.run(
            [
                str(python),
                "-m",
                "pip",
                "install",
                "--no-cache-dir",
                "faster-whisper==1.2.1",
                "kokoro-onnx==0.6.1",
                "espeakng-loader==0.2.4",
            ],
            check=True,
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
