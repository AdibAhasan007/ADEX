"""One fixed Bengali audition with Meta MMS; optional pinned public asset download."""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path
from urllib.request import urlopen

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

REVISION = "0da99de6074c8829121cdabfbdba423af18e8e56"
FILES = {
    "config.json": (1641, "1699c1667e2f2e8241ccc7be03759313c418c695", "git"),
    "model.safetensors": (
        145255160,
        "6a0e055ec13ecd0a07ead04dec7974a071846e64a9fe0c0b188f61b32a9bd5ba",
        "sha256",
    ),
    "special_tokens_map.json": (47, "e0b4d0ba3223df7fed1b310cdd614ea664884b82", "git"),
    "tokenizer_config.json": (287, "4a267cad9092701464dca5659f8a22a899fd05db", "git"),
    "vocab.json": (927, "038482361ba580f442580dd2c0ad08e8ed8baaf5", "git"),
}
TEXT = (
    "হ্যালো, আমি আপনার ব্যক্তিগত সহকারী। "
    "আপনার নতুন আইডিয়া নিয়ে কাজ করতে আমি প্রস্তুত। আজ আমরা কী তৈরি করব?"
)


def valid(data, size, digest, kind):
    actual = (
        hashlib.sha256(data).hexdigest() if kind == "sha256"
        else hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    )
    return len(data) == size and actual == digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1] / "Voice" / "mms-tts-ben"
    root.mkdir(exist_ok=True)
    for name, (size, digest, kind) in FILES.items():
        path = root / name
        if path.is_file() and valid(path.read_bytes(), size, digest, kind):
            continue
        if not args.download:
            raise RuntimeError(f"Missing or changed {name}; use --download to restore pinned assets.")
        url = f"https://huggingface.co/facebook/mms-tts-ben/resolve/{REVISION}/{name}"
        with urlopen(url, timeout=60) as response:
            data = response.read(size + 1)
        if not valid(data, size, digest, kind):
            raise ValueError(f"Official asset checksum mismatch: {name}")
        path.write_bytes(data)
        print(f"Verified {name}", flush=True)

    import numpy as np
    import soundfile as sf
    import torch
    from transformers import AutoTokenizer, VitsModel

    torch.set_num_threads(4)
    torch.manual_seed(42)
    model = VitsModel.from_pretrained(root, local_files_only=True, use_safetensors=True).eval()
    tokenizer = AutoTokenizer.from_pretrained(root, local_files_only=True)
    inputs = tokenizer(TEXT, return_tensors="pt")
    started = time.perf_counter()
    with torch.inference_mode():
        samples = model(**inputs).waveform.squeeze().numpy()
    seconds = round(time.perf_counter() - started, 3)
    rate = model.config.sampling_rate
    duration = len(samples) / rate
    if samples.ndim != 1 or not 1 <= duration <= 20 or not np.isfinite(samples).all():
        raise ValueError("Invalid audition audio")
    if float(np.abs(samples).max()) < 0.001:
        raise ValueError("Silent audition audio")
    output = root / "bengali-meta-mms.wav"
    sf.write(output, samples, rate, subtype="PCM_16")
    report = {
        "model": "facebook/mms-tts-ben", "revision": REVISION,
        "license": "CC-BY-NC-4.0", "device": "cpu", "text": TEXT,
        "duration_seconds": round(duration, 3), "generation_seconds": seconds,
        "sample_rate": rate, "path": str(output),
        "scope": "Single-voice personal, noncommercial audition. Listening review pending.",
    }
    (root / "comparison.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Meta MMS: {duration:.2f}s audio, {seconds:.2f}s generation", flush=True)


if __name__ == "__main__":
    main()
