"""Bounded local Bengali synthesis with the owner's approved stock speakers."""

import hashlib
import io
import json
import os
from contextlib import contextmanager
from functools import partial
from pathlib import Path
import wave

from .audio import decode_pcm
from .profiles import voice_root

FILES = json.loads(Path(__file__).with_name("bengali-assets.json").read_text(encoding="utf-8"))
_validated = {}
_model = None
_prompt_tokenizer = None
_caption_tokenizer = None


@contextmanager
def _checkpoint_loader():
    """Avoid native Windows mmap faults in the single-model speech worker."""
    if os.name != "nt":
        yield
        return
    from transformers import modeling_utils

    # Pinned Transformers calls this alias; keep the override local to model loading.
    # Safetensors' supported pread backend avoids the failing Torch storage slice.
    original = modeling_utils.safe_load_file
    modeling_utils.safe_load_file = partial(original, backend="pread")
    try:
        yield
    finally:
        modeling_utils.safe_load_file = original


def validate_assets(root=None):
    root = voice_root() if root is None else root
    try:
        signature = tuple(
            (name, (root / name).stat().st_size, (root / name).stat().st_mtime_ns) for name in FILES
        )
        key = str(root.resolve())
        if _validated.get(key) == signature:
            return True

        # Check disk signature cache to avoid 9-second full SHA-256 re-hashing on fresh worker subprocesses
        cache_file = root / ".bengali-assets.sig"
        try:
            if cache_file.is_file():
                cached_sig = json.loads(cache_file.read_text(encoding="utf-8"))
                if [list(item) for item in signature] == cached_sig:
                    _validated[key] = signature
                    return True
        except Exception:
            pass

        for name, (size, digest) in FILES.items():
            path = root / name
            if path.stat().st_size != size:
                return False
            with path.open("rb") as reader:
                if hashlib.file_digest(reader, "sha256").hexdigest() != digest:
                    return False
        _validated[key] = signature
        try:
            cache_file.write_text(json.dumps([list(item) for item in signature]), encoding="utf-8")
        except Exception:
            pass
        return True
    except OSError:
        return False


def synthesize_bengali(text, *, speaker):
    if (
        speaker not in ("Tapan", "Rashmi")
        or not isinstance(text, str)
        or not 1 <= len(text.strip()) <= 300
    ):
        raise ValueError("Choose Tapan or Rashmi and a short Bengali phrase.")
    if not validate_assets():
        raise ValueError(
            "Selected Bengali voice assets are missing or changed. Restore the verified Voice assets."
        )

    import numpy as np
    import torch
    from parler_tts import ParlerTTSForConditionalGeneration
    from transformers import AutoTokenizer

    global _model, _prompt_tokenizer, _caption_tokenizer
    if not torch.cuda.is_available():
        raise ValueError("Selected Bengali voices need the local CUDA speech runtime.")
    torch.set_num_threads(4)
    if _model is None:
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float32
        required = (3 if dtype == torch.bfloat16 else 5.5) * 2**30
        if torch.cuda.mem_get_info()[0] < required:
            raise ValueError(
                "Not enough free GPU memory for Bengali speech. Close other GPU work and retry."
            )
        root = voice_root()
        with _checkpoint_loader():
            model = ParlerTTSForConditionalGeneration.from_pretrained(
                root,
                local_files_only=True,
                use_safetensors=True,
                torch_dtype=dtype,
                low_cpu_mem_usage=True,
                device_map="cuda:0",
            )
        _model = model.eval()
        _prompt_tokenizer = AutoTokenizer.from_pretrained(root, local_files_only=True)
        _caption_tokenizer = AutoTokenizer.from_pretrained(
            root / "description-tokenizer", local_files_only=True
        )
    caption = (
        f"{speaker} speaks in Bengali in a clear and natural conversational voice, "
        "at a normal pace. The recording is very high quality, very clear audio, "
        "with no background noise."
    )
    prompt = _prompt_tokenizer(text, return_tensors="pt").to("cuda:0")
    description = _caption_tokenizer(caption, return_tensors="pt").to("cuda:0")
    torch.manual_seed(42)
    with torch.inference_mode():
        max_tokens = min(1200, max(350, len(text.strip()) * 12))
        output = _model.generate(
            input_ids=description.input_ids,
            attention_mask=description.attention_mask,
            prompt_input_ids=prompt.input_ids,
            prompt_attention_mask=prompt.attention_mask,
            max_new_tokens=max_tokens,
            max_time=45,
        )
    samples = output.float().cpu().numpy().squeeze()
    rate = _model.config.sampling_rate
    if samples.ndim != 1 or not rate <= len(samples) <= rate * 20 or not np.isfinite(samples).all():
        raise ValueError("Bengali synthesis returned invalid or oversized audio.")
    target = io.BytesIO()
    with wave.open(target, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(rate)
        writer.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    data = target.getvalue()
    decode_pcm(data)
    return data
