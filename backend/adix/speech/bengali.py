"""Bounded local Bengali synthesis with the owner's approved stock speakers."""

import hashlib
import io
import json
import os
from contextlib import contextmanager
from functools import partial
from pathlib import Path
import threading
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
    import safetensors
    from transformers import modeling_utils

    # Pinned Transformers calls these aliases; keep the override local to model loading.
    # Safetensors' supported pread backend avoids the failing Torch storage slice and pagefile exhaustion.
    original_load = modeling_utils.safe_load_file
    orig_safetensors_open = safetensors.safe_open
    orig_mu_open = getattr(modeling_utils, "safe_open", orig_safetensors_open)

    def _pread_open(filename, framework="pt", device="cpu", *args, **kwargs):
        kwargs["backend"] = "pread"
        return orig_safetensors_open(filename, framework=framework, device=device, *args, **kwargs)

    modeling_utils.safe_load_file = partial(original_load, backend="pread")
    modeling_utils.safe_open = _pread_open
    safetensors.safe_open = _pread_open
    try:
        yield
    finally:
        modeling_utils.safe_load_file = original_load
        modeling_utils.safe_open = orig_mu_open
        safetensors.safe_open = orig_safetensors_open


def validate_assets(root=None):
    root = voice_root() if root is None else root
    if validate_fast_assets(root):
        return True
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


FAST_FILES = {
    "bengali-vits/bn-multi_low.onnx": (
        76363490,
        "927e4421ae66647dfe2c30737608abbbbf0c91770829454676bfad9e03303e86",
    ),
    "bengali-vits/tokens.txt": (
        298,
        "e74ec999bddda6fd1a3f25d132e5703633a9124e456033f5be25cf2524972c72",
    ),
}

_fast_engine = None
_espeak_lib = None
_fast_valid_tokens = None
_fast_epitran = None
_fast_lock = threading.RLock()
_fast_validated = {}


def _read_fast_tokens(path):
    """Read Piper's one-codepoint vocabulary without stripping its space token."""
    tokens = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        symbol, separator, index = line.rpartition(" ")
        if not separator or len(symbol) != 1 or not index.isdecimal():
            raise ValueError("Invalid Bengali phoneme vocabulary.")
        tokens.add(ord(symbol))
    if ord(" ") not in tokens:
        raise ValueError("Bengali phoneme vocabulary is missing its word-space token.")
    return tokens


def _fast_phonemes(text, lib, tokens):
    """Drain every native eSpeak clause while preserving model word boundaries."""
    import ctypes
    import re

    cleaned = re.sub(r"[()\[\]{}*#\"'`~_<>—–/\\]+", " ", text).strip()
    if not cleaned:
        raise ValueError("No speech text remains after formatting removal.")
    encoded = cleaned.encode("utf-8")
    buffer = ctypes.create_string_buffer(encoded)
    start = ctypes.addressof(buffer)
    pointer = ctypes.c_void_p(start)
    codepoints = []
    for _ in range(len(encoded) + 1):
        if not pointer.value:
            break
        previous = pointer.value
        raw = lib.espeak_TextToPhonemes(ctypes.byref(pointer), 1, 0x02)
        if pointer.value is not None and not previous < pointer.value <= start + len(encoded):
            raise ValueError("Bengali phonemizer did not advance through its input.")
        if raw:
            phonemes = raw.decode("utf-8")
            cps = [ord(character) for character in phonemes if ord(character) in tokens]
            if cps:
                codepoints.append(cps)
    else:
        raise ValueError("Bengali phonemizer did not finish within its input bound.")
    if not codepoints:
        raise ValueError("No valid speech phonemes generated.")
    return codepoints


def _epitran_phonemes(text, tokens):
    """Use the bundled Bengali G2P map when eSpeak has no Bengali rules."""
    import re
    import unicodedata

    import epitran

    global _fast_epitran
    if _fast_epitran is None:
        _fast_epitran = epitran.Epitran("ben-Beng")
    cleaned = re.sub(r"[!?;:৷॥।]", ".", text)
    ipa = unicodedata.normalize("NFD", _fast_epitran.transliterate(cleaned))
    replacements = {
        "ɕ": "ʃ",
        "ʑ": "ʒ",
        "ʂ": "ʃ",
        "ɽ": "r",
        "ʐ": "ʒ",
        # Epitran writes Bengali য/জ as d͡z. The verified model vocabulary
        # represents the voiced affricate with the available ʒ symbol.
        "z": "ʒ",
    }
    codepoints = []
    for character in ipa:
        character = replacements.get(character, character)
        if unicodedata.combining(character):
            continue
        if ord(character) not in tokens:
            raise ValueError(
                f"Bengali G2P produced an unsupported phoneme: U+{ord(character):04X}."
            )
        codepoints.append(ord(character))
    if not codepoints:
        raise ValueError("Bengali G2P produced no valid phonemes.")
    return [codepoints]


def validate_fast_assets(root=None):
    root = voice_root() if root is None else root
    try:
        signature = tuple(
            (name, (root / name).stat().st_size, (root / name).stat().st_mtime_ns)
            for name in FAST_FILES
        )
        key = str(root.resolve())
        if _fast_validated.get(key) == signature:
            return True
        for name, (size, digest) in FAST_FILES.items():
            path = root / name
            if not path.is_file() or path.stat().st_size != size:
                return False
            with path.open("rb") as reader:
                if hashlib.file_digest(reader, "sha256").hexdigest() != digest:
                    return False
        _fast_validated[key] = signature
        return True
    except OSError:
        return False


def synthesize_bengali_fast(text: str, *, speaker: str) -> bytes:
    import ctypes
    import numpy as np
    import sherpa_onnx
    import espeakng_loader

    if speaker not in ("Tapan", "Rashmi") or not isinstance(text, str) or not 1 <= len(text.strip()) <= 300:
        raise ValueError("Choose Tapan or Rashmi and a short Bengali phrase.")
    global _fast_engine, _espeak_lib, _fast_valid_tokens
    root = voice_root()
    with _fast_lock:
        if _fast_engine is None:
            tokens_path = root / "bengali-vits" / "tokens.txt"
            vits_config = sherpa_onnx.OfflineTtsVitsModelConfig(
                model=str(root / "bengali-vits" / "bn-multi_low.onnx"),
                tokens=str(tokens_path),
            )
            tokens = _read_fast_tokens(tokens_path)
            engine = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(
                model=sherpa_onnx.OfflineTtsModelConfig(vits=vits_config, num_threads=4, provider="cpu")
            ))
            _fast_engine, _fast_valid_tokens = engine, tokens
        sid = 0 if speaker == "Tapan" else 1
        if not 0 <= sid < _fast_engine.num_speakers:
            raise ValueError("Configured Bengali speaker is unavailable in the installed model.")
        if _espeak_lib is None:
            lib = ctypes.cdll.LoadLibrary(espeakng_loader.get_library_path())
            lib.espeak_Initialize.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
            lib.espeak_Initialize.restype = ctypes.c_int
            lib.espeak_SetVoiceByName.argtypes = [ctypes.c_char_p]
            lib.espeak_SetVoiceByName.restype = ctypes.c_int
            # The loader returns the actual espeak-ng-data directory. Passing
            # its parent silently falls back to the default English voice.
            data_path = str(Path(espeakng_loader.get_data_path())).encode("utf-8")
            if lib.espeak_Initialize(2, 0, data_path, 1 << 15) <= 0 or lib.espeak_SetVoiceByName(b"bn") != 0:
                raise ValueError("Bengali phonemizer data or voice is unavailable.")
            lib.espeak_TextToPhonemes.restype = ctypes.c_char_p
            lib.espeak_TextToPhonemes.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_int, ctypes.c_int]
            _espeak_lib = lib

        try:
            codepoints = _fast_phonemes(text, _espeak_lib, _fast_valid_tokens)
        except ValueError as error:
            if str(error) != "No valid speech phonemes generated.":
                raise
            codepoints = _epitran_phonemes(text, _fast_valid_tokens)

        config = sherpa_onnx.GenerationConfig()
        config.phoneme_codepoints = codepoints
        config.sid = sid
        config.speed = 0.88

        audio = _fast_engine.generate("", config=config)
        samples = np.array(audio.samples, dtype=np.float32)
        rate = audio.sample_rate

        # Ensure audio satisfies bounded duration (1.0 to 20.0 seconds for decode_pcm contract)
        if len(samples) < rate:
            samples = np.pad(samples, (0, rate - len(samples)), mode="constant")
        elif len(samples) > rate * 20:
            samples = samples[: rate * 20]

        if samples.ndim != 1 or not rate <= len(samples) <= rate * 20 or not np.isfinite(samples).all():
            raise ValueError("Bengali synthesis returned invalid or oversized audio.")

        target = io.BytesIO()
        with wave.open(target, "wb") as writer:
            writer.setnchannels(1)
            writer.setsampwidth(2)
            writer.setframerate(rate)
            writer.writeframes((np.clip(samples, -1.0, 1.0) * 32767).astype("<i2").tobytes())
        data = target.getvalue()
        decode_pcm(data)
        return data


def synthesize_bengali(text, *, speaker):
    if (
        speaker not in ("Tapan", "Rashmi")
        or not isinstance(text, str)
        or not 1 <= len(text.strip()) <= 300
    ):
        raise ValueError("Choose Tapan or Rashmi and a short Bengali phrase.")

    if validate_fast_assets():
        return synthesize_bengali_fast(text, speaker=speaker)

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
