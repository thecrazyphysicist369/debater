import json
import os
import soundfile as sf
import numpy as np
from pathlib import Path
from ..config import XTTS_MODEL_NAME
from .runtime_log import log_event
from .torch_device import resolve_torch_device

_model = None
_device = None
_loading = False
_loaded = False
_error = None


def get_status() -> dict:
    return {
        "engine": "xtts",
        "loaded": _loaded,
        "loading": _loading,
        "error": _error,
        "device": _device or resolve_torch_device(),
        "model": XTTS_MODEL_NAME,
    }


def _get_model():
    global _model, _device, _loading, _loaded, _error
    if _model is not None:
        return _model

    _loading = True
    _error = None
    try:
        log_event("xtts.init", f"Initializing XTTS model: {XTTS_MODEL_NAME}")
        # Prevent Coqui CPML prompt from calling input() in server process.
        if os.environ.get("COQUI_TOS_AGREED") != "1":
            os.environ["COQUI_TOS_AGREED"] = "1"
            log_event("xtts.tos", "Set COQUI_TOS_AGREED=1 to avoid interactive TOS prompt")
        from TTS.api import TTS
        _device = resolve_torch_device()
        _model = TTS(XTTS_MODEL_NAME).to(_device)
        _loaded = True
        log_event("xtts.ready", f"XTTS model ready on {_device}")
    except Exception as e:
        _error = str(e)
        _loaded = False
        log_event("xtts.error", f"XTTS init failed: {e}", level="error")
        raise
    finally:
        _loading = False

    return _model


def is_available() -> bool:
    try:
        import TTS  # noqa: F401
        return True
    except ImportError:
        return False


def preload():
    """Pre-download and load the XTTS model into GPU memory."""
    _get_model()


def _resolve_xtts_reference_paths(speaker_wav: str) -> str | list[str]:
    """Prefer metadata reference_wavs for long recordings split into XTTS-sized segments."""
    if not speaker_wav:
        return speaker_wav
    p = Path(speaker_wav)
    meta_path = p.parent / "metadata.json"
    if not meta_path.is_file():
        return speaker_wav
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return speaker_wav
    refs = meta.get("reference_wavs")
    if not isinstance(refs, list) or not refs:
        return speaker_wav
    existing = [r for r in refs if r and Path(r).is_file()]
    if not existing:
        return speaker_wav
    if len(existing) == 1:
        return existing[0]
    return existing


def synthesize(text: str, speaker_wav: str, output_path: str, language: str | None = None, **kwargs) -> str:
    model = _get_model()
    ref_arg = _resolve_xtts_reference_paths(speaker_wav)
    log_event("xtts.synthesize.start", f"Synthesizing text ({len(text)} chars) using speaker sample")
    kw = dict(kwargs)
    # Some XTTS/transformers kwargs are type-strict (e.g. repetition_penalty must be float).
    for k in ("temperature", "length_penalty", "repetition_penalty", "top_p", "speed"):
        if k in kw and kw[k] is not None:
            try:
                kw[k] = float(kw[k])
            except (TypeError, ValueError):
                kw.pop(k, None)
    for k in ("top_k", "num_beams", "gpt_cond_len", "gpt_cond_chunk_len", "max_ref_len"):
        if k in kw and kw[k] is not None:
            try:
                kw[k] = int(kw[k])
            except (TypeError, ValueError):
                kw.pop(k, None)
    for k in ("sound_norm_refs", "enable_text_splitting", "do_sample"):
        if k in kw and kw[k] is not None:
            kw[k] = bool(kw[k])
    lang = kw.pop("language", language if language is not None else "en")
    split_sentences = kw.pop("split_sentences", True)
    model.tts_to_file(
        text=text,
        speaker_wav=ref_arg,
        language=lang,
        file_path=output_path,
        split_sentences=split_sentences,
        **kw,
    )
    log_event("xtts.synthesize.done", f"Wrote XTTS output: {output_path}")
    return output_path


def synthesize_segments(
    segments: list[dict],
    voice_map: dict[str, str],
    output_dir: str,
    language: str = "en",
) -> list[str]:
    """
    segments: [{"speaker": "Name", "text": "..."}]
    voice_map: {"Name": "/path/to/sample.wav"}
    Returns list of generated audio file paths.
    """
    paths = []
    for i, seg in enumerate(segments):
        speaker = seg["speaker"]
        text = seg["text"]
        wav_path = voice_map.get(speaker)

        if not wav_path or not os.path.exists(wav_path):
            wav_path = _get_default_speaker()

        out = os.path.join(output_dir, f"seg_{i:04d}.wav")
        synthesize(text, wav_path, out, language=language)
        paths.append(out)

    return paths


def _get_default_speaker() -> str:
    default = Path(__file__).parent.parent.parent.parent / "data" / "voices" / "_default" / "sample.wav"
    if default.exists():
        return str(default)
    _create_silent_default(str(default))
    return str(default)


def _create_silent_default(path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    silence = np.zeros(24000, dtype=np.float32)
    sf.write(path, silence, 24000)


