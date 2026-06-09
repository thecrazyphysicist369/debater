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


def speaker_embedding(wav_path: str) -> "np.ndarray":
    """Return XTTS's speaker embedding for a clip (used as a speaker-similarity judge).

    Reuses the loaded XTTS speaker encoder so the optimization loss needs no extra
    model/dependency.
    """
    model = _get_model()
    xtts = getattr(getattr(model, "synthesizer", None), "tts_model", None)
    if xtts is None or not hasattr(xtts, "get_conditioning_latents"):
        raise RuntimeError("XTTS speaker encoder unavailable for embedding")
    _gpt_cond, spk = xtts.get_conditioning_latents(audio_path=[wav_path])
    return spk.squeeze().detach().cpu().numpy().astype(np.float32)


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
    _XTTS_ALLOWED = frozenset({
        "temperature", "length_penalty", "repetition_penalty", "top_k", "top_p",
        "speed", "do_sample", "num_beams", "enable_text_splitting",
        "gpt_cond_len", "gpt_cond_chunk_len", "max_ref_len", "sound_norm_refs",
    })
    kw = {k: v for k, v in kw.items() if k in _XTTS_ALLOWED}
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


# --- fine-tuned XTTS inference (Option C) -----------------------------------
_ft_cache: dict[str, object] = {}


def _load_finetuned(checkpoint_dir: str):
    """Load a fine-tuned Xtts model from a checkpoint dir (cached by path)."""
    if checkpoint_dir in _ft_cache:
        return _ft_cache[checkpoint_dir]
    from TTS.tts.configs.xtts_config import XttsConfig
    from TTS.tts.models.xtts import Xtts

    cp = Path(checkpoint_dir)
    config_path = cp / "config.json"
    vocab_path = cp / "vocab.json"
    model_path = cp / "model.pth"
    if not model_path.is_file():
        # Trainer may store best_model.pth / checkpoint_*.pth
        cands = sorted(cp.glob("best_model*.pth")) or sorted(cp.glob("checkpoint_*.pth"))
        if cands:
            model_path = cands[-1]
    if not (config_path.is_file() and model_path.is_file()):
        raise FileNotFoundError(f"Fine-tuned XTTS files missing in {checkpoint_dir}")

    device = resolve_torch_device()
    config = XttsConfig()
    config.load_json(str(config_path))
    model = Xtts.init_from_config(config)
    model.load_checkpoint(
        config,
        checkpoint_path=str(model_path),
        vocab_path=str(vocab_path) if vocab_path.is_file() else None,
        use_deepspeed=False,
    )
    if device == "cuda":
        model.cuda()
    log_event("xtts.finetuned.loaded", f"Loaded fine-tuned XTTS from {model_path}")
    _ft_cache[checkpoint_dir] = (model, config)
    return _ft_cache[checkpoint_dir]


def synthesize_finetuned(
    text: str,
    speaker_wav: str,
    output_path: str,
    checkpoint_dir: str,
    language: str = "en",
    **kwargs,
) -> str:
    model, _config = _load_finetuned(checkpoint_dir)
    gpt_cond_latent, speaker_embedding = model.get_conditioning_latents(
        audio_path=[speaker_wav],
        gpt_cond_len=int(kwargs.get("gpt_cond_len", 6)),
        max_ref_length=int(kwargs.get("max_ref_len", 30)),
    )
    out = model.inference(
        text,
        language,
        gpt_cond_latent,
        speaker_embedding,
        temperature=float(kwargs.get("temperature", 0.75)),
        length_penalty=float(kwargs.get("length_penalty", 1.0)),
        repetition_penalty=float(kwargs.get("repetition_penalty", 10.0)),
        top_k=int(kwargs.get("top_k", 50)),
        top_p=float(kwargs.get("top_p", 0.85)),
        speed=float(kwargs.get("speed", 1.0)),
    )
    wav = out["wav"]
    if not isinstance(wav, np.ndarray):
        wav = np.asarray(wav)
    sf.write(output_path, wav, 24000)
    log_event("xtts.finetuned.synth", f"Wrote fine-tuned XTTS output: {output_path}")
    return output_path


def _create_silent_default(path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    silence = np.zeros(24000, dtype=np.float32)
    sf.write(path, silence, 24000)


