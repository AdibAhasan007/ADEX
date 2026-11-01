"""Private selected-voice synthesis worker. Never silently changes voice engines."""

from contextlib import redirect_stdout
import hashlib
import json
import os
from pathlib import Path
import sys


def synthesize_request(request: dict, output: Path) -> dict:
    from adix.speech.audio import decode_pcm
    from adix.speech.conversation_service import MAX_AUDIO_BYTES, encode_request, prepare_request
    from adix.speech.profiles import selected_profile
    from adix.speech.selected import synthesize_selected

    if not isinstance(request, dict) or set(request) != {"text", "language", "gender"}:
        raise ValueError("Conversation synthesis expects only text, language and selected voice gender.")
    checked = prepare_request(request["text"], request["language"], request["gender"])
    if checked != request:
        raise ValueError("Conversation synthesis request was not normalized/bounded.")
    engine = "vits" if request["language"] == "bn" else "kokoro"
    data, _ = synthesize_selected(request["text"], request["language"], request["gender"], required_engine=engine)
    if type(data) is not bytes or not 44 <= len(data) <= MAX_AUDIO_BYTES:
        raise ValueError("Selected voice returned oversized or invalid audio.")
    decode_pcm(data)
    with output.open("xb") as target:
        target.write(data)
    return {
        "request_sha256": hashlib.sha256(encode_request(request)).hexdigest(),
        "audio_sha256": hashlib.sha256(data).hexdigest(), "audio_bytes": len(data),
        "language": request["language"], "gender": request["gender"],
        "voice": selected_profile(request["gender"])[request["language"]][0],
    }


def main() -> int:
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from adix.owned_process_job import join_owned_windows_job
        _owned_job = join_owned_windows_job()
        os.environ.update({
            "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
            "HF_DATASETS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1",
            "OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2",
        })
        from adix.speech.conversation_service import MAX_REQUEST_BYTES
        output, = sys.argv[1:]
        data = sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1)
        if len(data) > MAX_REQUEST_BYTES:
            raise ValueError("Conversation speech request exceeds its limit.")
        request = json.loads(data)
        with redirect_stdout(sys.stderr):
            result = synthesize_request(request, Path(output))
        print(json.dumps(result, ensure_ascii=True, allow_nan=False), flush=True)
        return 0
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
