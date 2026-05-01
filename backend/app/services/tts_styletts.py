import os
import numpy as np
import soundfile as sf
from pathlib import Path

_model = None
_loaded = False
_loading = False
_error = None


def get_status() -> dict:
    return {
        "engine": "styletts2",
        "loaded": _loaded,
        "loading": _loading,
        "error": _error,
        "device": "cuda",
        "model": "styletts2 (LibriTTS default)",
    }


def _get_model():
    global _model, _loaded, _loading, _error
    if _model is not None:
        return _model

    _loading = True
    _error = None
    try:
        from styletts2 import tts as StyleTTS2
        _model = StyleTTS2()
        _loaded = True
    except Exception as e:
        _error = str(e)
        _loaded = False
        raise
    finally:
        _loading = False

    return _model


def is_available() -> bool:
    try:
        import styletts2  # noqa: F401
        return True
    except ImportError:
        return False


def preload():
    """Pre-download and load the StyleTTS2 model into GPU memory."""
    _get_model()


def synthesize(text: str, speaker_wav: str, output_path: str, **kwargs) -> str:
    model = _get_model()
    wav = model.inference(
        text,
        target_voice_path=speaker_wav,
        output_wav_file=output_path,
    )
    if wav is not None and not os.path.exists(output_path):
        if isinstance(wav, np.ndarray):
            sf.write(output_path, wav, 24000)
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
        synthesize(text, wav_path, out)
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
