from contextlib import nullcontext
import io
import sys
from types import SimpleNamespace
import wave

import numpy as np
import pytest

from adix.speech import bengali


@pytest.fixture
def runtime(monkeypatch, tmp_path):
    """Replace heavyweight library boundaries, retaining real audio validation."""
    state = SimpleNamespace(
        available=True,
        bf16=True,
        free=8 * 2**30,
        loads=[],
        tokenizers=[],
        generation=None,
        checkpoint_loads=[],
        fail_load=False,
        samples=(np.sin(np.arange(16000) * 0.1) * 0.2).astype(np.float32),
    )

    class Tensor:
        def float(self):
            return self

        def cpu(self):
            return self

        def numpy(self):
            return state.samples

    class Tokens(SimpleNamespace):
        def to(self, device):
            assert device == "cuda:0"
            return self

    class Tokenizer:
        def __call__(self, text, *, return_tensors):
            assert return_tensors == "pt" and text
            return Tokens(input_ids=object(), attention_mask=object())

        @staticmethod
        def from_pretrained(path, **kwargs):
            state.tokenizers.append((path, kwargs))
            return Tokenizer()

    class Model:
        config = SimpleNamespace(sampling_rate=16000)

        @staticmethod
        def from_pretrained(path, **kwargs):
            state.loads.append((path, kwargs))
            loaders.safe_load_file(path / "model.safetensors")
            if state.fail_load:
                raise ValueError("model load failed")
            return Model()

        def eval(self):
            return self

        def generate(self, **kwargs):
            state.generation = kwargs
            return Tensor()

    torch = SimpleNamespace(
        cuda=SimpleNamespace(
            is_available=lambda: state.available,
            is_bf16_supported=lambda: state.bf16,
            mem_get_info=lambda: (state.free, 8 * 2**30),
        ),
        bfloat16="bf16",
        float32="fp32",
        inference_mode=nullcontext,
        set_num_threads=lambda count: None,
        manual_seed=lambda seed: None,
    )
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setitem(
        sys.modules, "parler_tts", SimpleNamespace(ParlerTTSForConditionalGeneration=Model)
    )
    def safe_load_file(path, *, backend="mmap"):
        state.checkpoint_loads.append((path, backend))

    loaders = SimpleNamespace(safe_load_file=safe_load_file)
    state.loaders = loaders
    state.original_loader = safe_load_file
    monkeypatch.setitem(
        sys.modules, "transformers", SimpleNamespace(AutoTokenizer=Tokenizer, modeling_utils=loaders)
    )
    monkeypatch.setattr(bengali, "validate_assets", lambda: True)
    monkeypatch.setattr(bengali, "voice_root", lambda: tmp_path)
    for name in ("_model", "_prompt_tokenizer", "_caption_tokenizer"):
        monkeypatch.setattr(bengali, name, None)
    return state


@pytest.mark.parametrize("fail_load", [False, True])
def test_windows_uses_non_mmap_checkpoint_reader_and_restores_on_exit(
    runtime, monkeypatch, tmp_path, fail_load
):
    monkeypatch.setattr(bengali, "os", SimpleNamespace(name="nt"), raising=False)
    runtime.fail_load = fail_load
    if fail_load:
        with pytest.raises(ValueError, match="model load failed"):
            bengali.synthesize_bengali("বাংলা", speaker="Rashmi")
        assert bengali._model is None and not runtime.tokenizers
    else:
        bengali.synthesize_bengali("বাংলা", speaker="Rashmi")
    assert runtime.checkpoint_loads == [(tmp_path / "model.safetensors", "pread")]
    assert runtime.loaders.safe_load_file is runtime.original_loader


def test_non_windows_keeps_original_checkpoint_reader(runtime, monkeypatch, tmp_path):
    monkeypatch.setattr(bengali, "os", SimpleNamespace(name="posix"), raising=False)
    bengali.synthesize_bengali("বাংলা", speaker="Tapan")
    assert runtime.checkpoint_loads == [(tmp_path / "model.safetensors", "mmap")]
    assert runtime.loaders.safe_load_file is runtime.original_loader


def test_bengali_refuses_cpu_before_loading_model(runtime):
    runtime.available = False
    with pytest.raises(ValueError, match="CUDA"):
        bengali.synthesize_bengali("বাংলা", speaker="Rashmi")
    assert runtime.loads == [] and runtime.tokenizers == []


@pytest.mark.parametrize("bf16,free_gib", [(True, 2.99), (False, 5.49)])
def test_bengali_refuses_insufficient_vram_before_loading_model(runtime, bf16, free_gib):
    runtime.bf16, runtime.free = bf16, int(free_gib * 2**30)
    with pytest.raises(ValueError, match="GPU memory"):
        bengali.synthesize_bengali("বাংলা", speaker="Tapan")
    assert runtime.loads == [] and runtime.tokenizers == []


@pytest.mark.parametrize("bf16,dtype", [(True, "bf16"), (False, "fp32")])
def test_bengali_loads_only_local_safe_assets_and_bounds_generation(runtime, tmp_path, bf16, dtype):
    runtime.bf16 = bf16
    data = bengali.synthesize_bengali("বাংলা", speaker="Rashmi")
    assert runtime.loads == [
        (
            tmp_path,
            {
                "local_files_only": True,
                "use_safetensors": True,
                "torch_dtype": dtype,
                "low_cpu_mem_usage": True,
                "device_map": "cuda:0",
            },
        )
    ]
    assert runtime.tokenizers == [
        (tmp_path, {"local_files_only": True}),
        (tmp_path / "description-tokenizer", {"local_files_only": True}),
    ]
    generation = runtime.generation
    assert 0 < generation["max_new_tokens"] <= 1400
    assert 0 < generation["max_time"] <= 120
    assert all(
        generation[key] is not None
        for key in (
            "input_ids",
            "attention_mask",
            "prompt_input_ids",
            "prompt_attention_mask",
        )
    )
    with wave.open(io.BytesIO(data), "rb") as reader:
        assert (reader.getnchannels(), reader.getsampwidth(), reader.getframerate()) == (
            1,
            2,
            16000,
        )
        assert reader.getnframes() == 16000
        assert any(reader.readframes(16000))


@pytest.mark.parametrize("invalid", ["nan", "infinity", "oversized", "silent"])
def test_bengali_rejects_invalid_generated_audio(runtime, invalid):
    if invalid == "oversized":
        runtime.samples = np.full(320001, 0.1, dtype=np.float32)
    elif invalid == "silent":
        runtime.samples = np.zeros(16000, dtype=np.float32)
    else:
        runtime.samples[100] = np.nan if invalid == "nan" else np.inf
    with pytest.raises(ValueError, match="invalid|oversized|silent"):
        bengali.synthesize_bengali("বাংলা", speaker="Tapan")
