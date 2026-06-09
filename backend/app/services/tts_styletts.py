import os
import numpy as np
import soundfile as sf
from pathlib import Path
from .runtime_log import log_event
from .torch_device import resolve_torch_device

_model = None
_loaded = False
_loading = False
_error = None
_styletts_device: str | None = None


def get_status() -> dict:
    return {
        "engine": "styletts2",
        "loaded": _loaded,
        "loading": _loading,
        "error": _error,
        "device": _styletts_device or resolve_torch_device(),
        "model": "styletts2 (LibriTTS default)",
    }


def _get_model():
    global _model, _loaded, _loading, _error, _styletts_device
    if _model is not None:
        return _model

    _loading = True
    _error = None
    _cuda_visible_backup = os.environ.get("CUDA_VISIBLE_DEVICES", "__NOT_SET__")
    try:
        log_event("styletts.init", "Initializing StyleTTS2 model")
        use_cuda = resolve_torch_device() == "cuda"
        _styletts_device = "cuda" if use_cuda else "cpu"
        if use_cuda:
            if os.environ.get("CUDA_VISIBLE_DEVICES") == "":
                del os.environ["CUDA_VISIBLE_DEVICES"]
        else:
            os.environ["CUDA_VISIBLE_DEVICES"] = ""

        # StyleTTS2 checkpoints use pickle globals incompatible with PyTorch 2.6+
        # weights_only=True default. Patch torch.load for the duration of init.
        import torch
        _original_torch_load = torch.load
        torch.load = lambda *a, **kw: _original_torch_load(*a, **{**kw, "weights_only": False})

        from styletts2.tts import StyleTTS2
        _model = StyleTTS2()

        torch.load = _original_torch_load
        _loaded = True
        log_event("styletts.ready", f"StyleTTS2 model ready on {_styletts_device}")
    except Exception as e:
        _error = str(e)
        _loaded = False
        log_event("styletts.error", f"StyleTTS2 init failed: {e}", level="error")
        torch.load = _original_torch_load
        raise
    finally:
        _loading = False
        # Restore CUDA visibility for other stacks (e.g. XTTS) in the same worker.
        if _cuda_visible_backup == "__NOT_SET__":
            os.environ.pop("CUDA_VISIBLE_DEVICES", None)
        else:
            os.environ["CUDA_VISIBLE_DEVICES"] = _cuda_visible_backup

    return _model


def is_available() -> bool:
    try:
        from styletts2.tts import StyleTTS2  # noqa: F401
        return True
    except ImportError:
        return False


def preload():
    """Pre-download and load the StyleTTS2 model into GPU memory."""
    _get_model()


_STYLE_KEYS = frozenset(
    {"alpha", "beta", "diffusion_steps", "embedding_scale", "output_sample_rate", "long_t"}
)


def synthesize(text: str, speaker_wav: str, output_path: str, **kwargs) -> str:
    model = _get_model()
    log_event("styletts.synthesize.start", f"Synthesizing text ({len(text)} chars) using speaker sample")
    ref = speaker_wav if speaker_wav else None
    inf_kw = {k: v for k, v in kwargs.items() if k in _STYLE_KEYS}
    try:
        wav = model.inference(
            text,
            target_voice_path=ref,
            output_wav_file=output_path,
            **inf_kw,
        )
    except EOFError as e:
        # Some StyleTTS2 dependency paths can try interactive stdin in server contexts.
        _msg = "StyleTTS2 attempted interactive input (EOF)."
        log_event("styletts.synthesize.failed", f"{_msg} {e}", level="error")
        raise RuntimeError(
            "StyleTTS2 hit a non-interactive stdin path (EOF). "
            "Use XTTS for now or retry after loading StyleTTS2 model from Generate tab."
        ) from e
    if wav is not None and not os.path.exists(output_path):
        if isinstance(wav, np.ndarray):
            sf.write(output_path, wav, 24000)
    log_event("styletts.synthesize.done", f"Wrote StyleTTS2 output: {output_path}")
    return output_path


def synthesize_segments(
    segments: list[dict],
    voice_map: dict[str, str],
    output_dir: str,
    **kwargs,
) -> list[str]:
    paths = []
    for i, seg in enumerate(segments):
        speaker = seg["speaker"]
        text = seg["text"]
        wav_path = voice_map.get(speaker)

        if not wav_path or not os.path.exists(wav_path):
            wav_path = _get_default_speaker()

        out = os.path.join(output_dir, f"seg_{i:04d}.wav")
        synthesize(text, wav_path, out, **kwargs)
        paths.append(out)

    return paths


def _get_default_speaker() -> str:
    default = Path(__file__).parent.parent.parent.parent / "data" / "voices" / "_default" / "sample.wav"
    if default.exists():
        return str(default)
    os.makedirs(os.path.dirname(default), exist_ok=True)
    silence = np.zeros(24000, dtype=np.float32)
    sf.write(str(default), silence, 24000)
    return str(default)
