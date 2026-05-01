import torch
import os
import soundfile as sf
import numpy as np
from pathlib import Path
from ..config import XTTS_MODEL_NAME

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
        "device": _device or ("cuda" if torch.cuda.is_available() else "cpu"),
        "model": XTTS_MODEL_NAME,
    }


def _get_model():
    global _model, _device, _loading, _loaded, _error
    if _model is not None:
        return _model

    _loading = True
    _error = None
    try:
        from TTS.api import TTS
        _device = "cuda" if torch.cuda.is_available() else "cpu"
        _model = TTS(XTTS_MODEL_NAME).to(_device)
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
        import TTS  # noqa: F401
        return True
    except ImportError:
        return False


def preload():
    """Pre-download and load the XTTS model into GPU memory."""
    _get_model()


def synthesize(text: str, speaker_wav: str, output_path: str, language: str = "en") -> str:
    model = _get_model()
    model.tts_to_file(
        text=text,
        speaker_wav=speaker_wav,
        language=language,
        file_path=output_path,
    )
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
        synthesize(text, wav_path, out, language)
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
