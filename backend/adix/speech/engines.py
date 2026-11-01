"""CPU-only adapters. Call inside the bounded speech worker, never the event loop."""

import ctypes
import io
import os
import re
import threading
import time
import wave
from pathlib import Path

from .audio import decode_pcm
from .config import validate_weights

_lock = threading.Lock()
_lib = None
_rate = 0
_callback = None


def synthesize(text: str, language: str) -> bytes:
    if (
        language not in ("bn", "en")
        or not isinstance(text, str)
        or not 1 <= len(text.strip()) <= 1000
    ):
        raise ValueError("Choose a supported language and bounded text.")
    if language == "en":
        from .neural import synthesize_english

        return synthesize_english(text)
    global _lib, _rate, _callback
    with _lock:
        if _lib is None:
            import espeakng_loader

            _lib = ctypes.CDLL(espeakng_loader.get_library_path())
            _lib.espeak_Initialize.argtypes = [
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_char_p,
                ctypes.c_int,
            ]
            _lib.espeak_Initialize.restype = ctypes.c_int
            _lib.espeak_SetVoiceByName.argtypes = [ctypes.c_char_p]
            _lib.espeak_Synth.argtypes = [
                ctypes.c_void_p,
                ctypes.c_size_t,
                ctypes.c_uint,
                ctypes.c_int,
                ctypes.c_uint,
                ctypes.c_uint,
                ctypes.c_void_p,
                ctypes.c_void_p,
            ]
            _rate = _lib.espeak_Initialize(
                2, 0, str(Path(espeakng_loader.get_data_path()).parent).encode(), 1 << 15
            )
            if _rate <= 0:
                _lib = None
                raise ValueError("eSpeak voice data unavailable; run speech setup.")
        chunks = []
        length = 0
        overflow = False
        callback_type = ctypes.CFUNCTYPE(
            ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_void_p
        )

        @callback_type
        def collect(pointer, count, events):
            nonlocal length, overflow
            if pointer and count > 0:
                length += count
                if length > _rate * 20:
                    overflow = True
                    return 1
                chunks.append(ctypes.string_at(pointer, count * 2))
            return 0

        _callback = collect  # Keep C callback alive until synchronous synthesis finishes.
        _lib.espeak_SetSynthCallback.argtypes = [callback_type]
        _lib.espeak_SetSynthCallback(collect)
        if _lib.espeak_SetVoiceByName(language.encode()) != 0:
            raise ValueError("Requested offline voice is unavailable.")
        _lib.espeak_SetParameter(1, 150, 0)  # Rate, words per minute.
        encoded = text.encode("utf-8") + b"\0"
        if _lib.espeak_Synth(encoded, len(encoded), 0, 1, 0, 1, None, None) != 0 or overflow:
            raise ValueError("Speech synthesis failed or exceeded 20 seconds.")
        output = io.BytesIO()
        with wave.open(output, "wb") as writer:
            writer.setnchannels(1)
            writer.setsampwidth(2)
            writer.setframerate(_rate)
            raw_pcm = b"".join(chunks)
            if len(raw_pcm) < _rate * 2:
                raw_pcm += b"\x00" * (_rate * 2 - len(raw_pcm))
            writer.writeframes(raw_pcm)
        result = output.getvalue()
        decode_pcm(result)
        return result


class LocalTranscriber:
    def __init__(self, model_path: Path):
        if not validate_weights(model_path):
            raise ValueError("Local Whisper assets missing or changed; run speech setup.")
        from faster_whisper import WhisperModel

        threads = min(4, max(1, (os.cpu_count() or 4) // 2))
        self.model = WhisperModel(
            str(model_path.resolve()),
            device="cpu",
            compute_type="int8",
            cpu_threads=threads,
            num_workers=1,
            local_files_only=True,
        )

    def transcribe(self, data: bytes, language: str, initial_prompt: str | None = None):
        if language not in ("auto", "bn", "en"):
            raise ValueError("Unsupported transcription language.")
        samples = decode_pcm(data)
        started = time.perf_counter()
        options = dict(
            language=None if language == "auto" else language,
            beam_size=3,
            condition_on_previous_text=False,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500, speech_pad_ms=300),
            temperature=0,
            max_new_tokens=256,
        )
        if initial_prompt is not None:
            options["initial_prompt"] = initial_prompt

        segments, info = self.model.transcribe(samples, **options)
        text = " ".join(s.text.strip() for s in segments).strip()
        # Fallback pass without aggressive VAD filter if VAD filtered out short or soft speech
        if not text:
            fallback_options = dict(options)
            fallback_options["vad_filter"] = False
            segments, info = self.model.transcribe(samples, **fallback_options)
            text = " ".join(s.text.strip() for s in segments).strip()

        if "\ufffd" in text:
            raise ValueError("Recognition returned incomplete text. Try a shorter phrase.")
        if not text:
            raise ValueError("No usable speech recognized.")

        detected_lang = info.language
        if detected_lang not in ("bn", "en"):
            if re.search(r"[\u0980-\u09FF]", text):
                detected_lang = "bn"
            else:
                raise ValueError("Recognition detected an unsupported language; choose Bengali or English.")

        return {
            "text": text,
            "language": detected_lang,
            "elapsed_seconds": round(time.perf_counter() - started, 3),
        }
