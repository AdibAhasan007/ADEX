"""Fixed local Bengali auditions. Run with Voice/.venv, not the app environment."""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

MODEL_SHA256 = "c68daecb60f80c8f1faf0a6d2e6ddd6de8e224fb19750f3e9a33bca43c552c90"
TEXT = (
    "হ্যালো, আমি আপনার ব্যক্তিগত সহকারী। "
    "আপনার নতুন আইডিয়া নিয়ে কাজ করতে আমি প্রস্তুত। আজ আমরা কী তৈরি করব?"
)
PROFILES = (
    ("Arjun", "male"),
    ("Aditi", "female"),
)
ADDITIONAL_PROFILES = (
    ("Riya", "female"),
    ("Rashmi", "female"),
    ("Arnav", "male"),
    ("Tapan", "male"),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, default=Path(__file__).resolve().parents[1] / "Voice")
    parser.add_argument("--set", choices=("original", "additional"), default="original")
    parser.add_argument("--precision", choices=("auto", "float32"), default="auto")
    args = parser.parse_args()
    root = args.model_dir.resolve()
    weights = root / "model.safetensors"
    with weights.open("rb") as reader:
        if hashlib.file_digest(reader, "sha256").hexdigest() != MODEL_SHA256:
            raise ValueError("The model does not match the official Indic Parler-TTS weights.")

    import numpy as np
    import soundfile as sf
    import torch
    from parler_tts import ParlerTTSForConditionalGeneration
    from transformers import AutoTokenizer

    if not torch.cuda.is_available():
        raise RuntimeError("This bounded audition requires the laptop's CUDA GPU.")
    torch.set_num_threads(4)
    dtype = (
        torch.float32 if args.precision == "float32"
        else torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    )
    started = time.perf_counter()
    print("Loading verified local model on CUDA...", flush=True)
    model = ParlerTTSForConditionalGeneration.from_pretrained(
        root,
        local_files_only=True,
        use_safetensors=True,
        torch_dtype=dtype,
        low_cpu_mem_usage=True,
        device_map="cuda:0",
    ).eval()
    prompt_tokenizer = AutoTokenizer.from_pretrained(root, local_files_only=True)
    description_tokenizer = AutoTokenizer.from_pretrained(
        root / "description-tokenizer", local_files_only=True
    )
    torch.cuda.synchronize()
    load_seconds = round(time.perf_counter() - started, 3)
    output = root / ("previews" if args.set == "original" else "additional-previews")
    output.mkdir(exist_ok=True)
    results = []
    prompt = prompt_tokenizer(TEXT, return_tensors="pt").to("cuda:0")
    profiles = PROFILES if args.set == "original" else ADDITIONAL_PROFILES
    for name, gender in profiles:
        description = (
            f"{name} speaks at a moderate pace with a calm, slightly expressive voice. "
            "The recording is very clear, with no background noise and a close microphone."
        )
        if args.set == "additional":
            description = (
                f"{name} speaks in Bengali in a clear and natural conversational voice, "
                "at a normal pace. The recording is very high quality, very clear audio, "
                "with no background noise."
            )
        caption = description_tokenizer(description, return_tensors="pt").to("cuda:0")
        torch.manual_seed(42)
        torch.cuda.reset_peak_memory_stats()
        started = time.perf_counter()
        with torch.inference_mode():
            generated = model.generate(
                input_ids=caption.input_ids,
                attention_mask=caption.attention_mask,
                prompt_input_ids=prompt.input_ids,
                prompt_attention_mask=prompt.attention_mask,
                max_new_tokens=1400,
                max_time=120,
            )
        torch.cuda.synchronize()
        seconds = round(time.perf_counter() - started, 3)
        samples = generated.float().cpu().numpy().squeeze()
        rate = model.config.sampling_rate
        duration = len(samples) / rate
        if samples.ndim != 1 or not 1 <= duration <= 20 or not np.isfinite(samples).all():
            raise ValueError(f"Invalid or overlong output from {name}.")
        peak = float(np.abs(samples).max())
        if peak < 0.001:
            raise ValueError(f"Silent output from {name}.")
        path = output / f"bengali-{name.lower()}.wav"
        sf.write(path, samples, rate, subtype="PCM_16")
        results.append({
            "name": name,
            "gender": gender,
            "caption": description,
            "path": str(path),
            "generation_seconds": seconds,
            "duration_seconds": round(duration, 3),
            "sample_rate": rate,
            "peak_amplitude": peak,
            "gpu_peak_allocated_bytes": torch.cuda.max_memory_allocated(),
        })
        print(f"{name}: {duration:.2f}s audio, {seconds:.2f}s generation", flush=True)
    report = {
        "model": "ai4bharat/indic-parler-tts",
        "revision": "660bc53c64ae83150613264111708a0465211237",
        "weights_sha256": MODEL_SHA256,
        "device": torch.cuda.get_device_name(),
        "dtype": str(dtype),
        "text_attention": model.config.text_encoder._attn_implementation,
        "decoder_attention": model.config.decoder._attn_implementation,
        "load_seconds": load_seconds,
        "text": TEXT,
        "results": results,
        "scope": "Local fixed-text audition; listening review and application integration pending.",
    }
    (output / "comparison.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("Bengali audition files saved locally.", flush=True)


if __name__ == "__main__":
    main()
