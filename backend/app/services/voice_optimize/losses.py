"""Perceptual loss terms comparing generated audio to a target speaker.

Every evaluator (speaker encoder, pitch model, ASR) is loaded lazily and only
when its loss term is enabled, so a run that uses only MCD never downloads
Whisper, etc. Each term is wrapped defensively: if one fails it is dropped
(weight 0) rather than killing the whole optimization.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from ..runtime_log import log_event
from ..torch_device import resolve_torch_device

# Loss term keys used in weights / enabled dicts.
TERMS = ("speaker", "pitch", "mcd", "prosody", "asr")

DEFAULT_WEIGHTS: dict[str, float] = {
    "speaker": 1.0,
    "pitch": 0.6,
    "mcd": 0.6,
    "prosody": 0.3,
    "asr": 0.4,
}

_SR = 16000

# --- lazy singletons --------------------------------------------------------
_asr_model = None
_asr_proc = None
_asr_size = None


def _device() -> str:
    return resolve_torch_device()


def _get_asr(size: str = "small"):
    """Lazy Whisper ASR via transformers model classes.

    We deliberately avoid transformers.pipelines, which eagerly imports PyAV
    (its native DLL can be blocked by Windows Application Control).
    """
    global _asr_model, _asr_proc, _asr_size
    if _asr_model is None or _asr_size != size:
        from transformers import WhisperForConditionalGeneration, WhisperProcessor

        use_cuda = _device() == "cuda"
        log_event("train.loss.asr.init", f"Loading Whisper '{size}' on {'cuda' if use_cuda else 'cpu'}")
        proc = WhisperProcessor.from_pretrained(f"openai/whisper-{size}")
        model = WhisperForConditionalGeneration.from_pretrained(f"openai/whisper-{size}")
        if use_cuda:
            model = model.to("cuda")
        model.eval()
        _asr_proc = proc
        _asr_model = model
        _asr_size = size
    return _asr_model, _asr_proc


def _get_whisper(size: str = "small"):
    global _whisper_model, _whisper_size
    if _whisper_model is None or _whisper_size != size:
        from faster_whisper import WhisperModel

        if _device() == "cuda":
            dev, compute = "cuda", "float16"
        else:
            dev, compute = "cpu", "int8"
        log_event("train.loss.asr.init", f"Loading faster-whisper '{size}' on {dev}")
        _whisper_model = WhisperModel(size, device=dev, compute_type=compute)
        _whisper_size = size
    return _whisper_model


# --- low-level audio helpers ------------------------------------------------
def load_audio(path: str, sr: int = _SR) -> np.ndarray:
    import librosa

    y, _ = librosa.load(path, sr=sr, mono=True)
    if y.size == 0:
        return y
    peak = float(np.max(np.abs(y)))
    if peak > 0:
        y = y / peak
    return y.astype(np.float32)


def embed(path: str) -> np.ndarray:
    """Speaker embedding via XTTS's own speaker encoder (no extra dependency)."""
    from ..tts_xtts import speaker_embedding

    return speaker_embedding(path)


def f0_contour(path: str) -> np.ndarray:
    """Voiced F0 values (Hz) via torchcrepe; empty array if none detected."""
    import torch
    import torchcrepe

    y = load_audio(path, _SR)
    if y.size < _SR // 10:
        return np.array([], dtype=np.float32)
    dev = "cuda" if _device() == "cuda" else "cpu"
    audio = torch.tensor(y, dtype=torch.float32, device=dev).unsqueeze(0)
    hop = 160  # 10ms @ 16k
    pitch, periodicity = torchcrepe.predict(
        audio,
        _SR,
        hop,
        fmin=50.0,
        fmax=550.0,
        model="tiny",
        batch_size=512,
        device=dev,
        return_periodicity=True,
    )
    pitch = pitch.squeeze(0).cpu().numpy()
    periodicity = periodicity.squeeze(0).cpu().numpy()
    voiced = pitch[(periodicity > 0.5) & np.isfinite(pitch)]
    return voiced.astype(np.float32)


def f0_stats(path: str) -> dict[str, float]:
    voiced = f0_contour(path)
    if voiced.size == 0:
        return {"mean": 0.0, "std": 0.0, "range": 0.0, "voiced": 0.0}
    return {
        "mean": float(np.mean(voiced)),
        "std": float(np.std(voiced)),
        "range": float(np.percentile(voiced, 95) - np.percentile(voiced, 5)),
        "voiced": float(voiced.size),
    }


def mfcc_seq(path: str, n_mfcc: int = 13) -> np.ndarray:
    import librosa

    y = load_audio(path, _SR)
    if y.size == 0:
        return np.zeros((n_mfcc, 1), dtype=np.float32)
    m = librosa.feature.mfcc(y=y, sr=_SR, n_mfcc=n_mfcc, hop_length=160)
    return m.astype(np.float32)


def rate_energy(path: str) -> dict[str, float]:
    import librosa

    y = load_audio(path, _SR)
    if y.size == 0:
        return {"voiced_ratio": 0.0, "rms_mean": 0.0, "rms_std": 0.0, "dur": 0.0}
    rms = librosa.feature.rms(y=y, hop_length=160)[0]
    intervals = librosa.effects.split(y, top_db=30)
    voiced_dur = float(sum((b - a) for a, b in intervals)) / _SR if len(intervals) else 0.0
    dur = float(y.size) / _SR
    return {
        "voiced_ratio": (voiced_dur / dur) if dur > 0 else 0.0,
        "rms_mean": float(np.mean(rms)),
        "rms_std": float(np.std(rms)),
        "dur": dur,
    }


def transcribe(path: str, size: str = "small", with_timestamps: bool = False):
    """Transcribe in <=30s windows so long clips work without the pipeline API."""
    import torch

    model, proc = _get_asr(size)
    audio = load_audio(path, _SR)
    dev = next(model.parameters()).device
    win = 30 * _SR
    n = max(1, math.ceil(len(audio) / win))

    texts: list[str] = []
    chunks: list[dict[str, Any]] = []
    for w in range(n):
        seg = audio[w * win : (w + 1) * win]
        if seg.size < _SR // 10:
            continue
        inputs = proc(seg, sampling_rate=_SR, return_tensors="pt")
        feats = inputs.input_features.to(dev)
        with torch.no_grad():
            ids = model.generate(feats, return_timestamps=with_timestamps, max_new_tokens=440)
        if with_timestamps:
            dec = proc.batch_decode(ids, skip_special_tokens=True, output_offsets=True)[0]
            texts.append(dec.get("text", ""))
            base = w * 30.0
            for o in dec.get("offsets", []):
                ts = o.get("timestamp") or (None, None)
                if ts[0] is None:
                    continue
                end = ts[1] if ts[1] is not None else ts[0]
                chunks.append({"timestamp": (ts[0] + base, end + base), "text": o.get("text", "")})
        else:
            texts.append(proc.batch_decode(ids, skip_special_tokens=True)[0])

    text = " ".join(t.strip() for t in texts).strip()
    if with_timestamps:
        return {"text": text, "chunks": chunks}
    return text


# --- target feature container ----------------------------------------------
@dataclass
class AudioFeatures:
    embedding: np.ndarray | None = None
    f0: dict[str, float] = field(default_factory=dict)
    mfcc: np.ndarray | None = None
    rate: dict[str, float] = field(default_factory=dict)


def extract_features(path: str, enabled: dict[str, bool]) -> AudioFeatures:
    feats = AudioFeatures()
    if enabled.get("speaker"):
        try:
            feats.embedding = embed(path)
        except Exception as e:  # noqa: BLE001
            log_event("train.loss.speaker.skip", f"Speaker embed failed: {e}", level="warning")
    if enabled.get("pitch"):
        try:
            feats.f0 = f0_stats(path)
        except Exception as e:  # noqa: BLE001
            log_event("train.loss.pitch.skip", f"F0 extraction failed: {e}", level="warning")
    if enabled.get("mcd"):
        try:
            feats.mfcc = mfcc_seq(path)
        except Exception as e:  # noqa: BLE001
            log_event("train.loss.mcd.skip", f"MFCC extraction failed: {e}", level="warning")
    if enabled.get("prosody"):
        try:
            feats.rate = rate_energy(path)
        except Exception as e:  # noqa: BLE001
            log_event("train.loss.prosody.skip", f"Prosody extraction failed: {e}", level="warning")
    return feats


# --- individual term distances (each ~[0,1+]) -------------------------------
def _speaker_distance(a: np.ndarray, b: np.ndarray) -> float:
    denom = (np.linalg.norm(a) * np.linalg.norm(b)) or 1e-8
    cos = float(np.dot(a, b) / denom)
    return max(0.0, min(2.0, 1.0 - cos))


def _pitch_distance(t: dict[str, float], g: dict[str, float]) -> float:
    def rel(key: str) -> float:
        tv, gv = t.get(key, 0.0), g.get(key, 0.0)
        base = max(abs(tv), 1e-3)
        return min(1.5, abs(tv - gv) / base)

    return float(0.5 * rel("mean") + 0.3 * rel("std") + 0.2 * rel("range"))


def _mcd_distance(t: np.ndarray, g: np.ndarray) -> float:
    import librosa

    if t is None or g is None or t.shape[1] < 2 or g.shape[1] < 2:
        return 1.0
    # DTW align on MFCC (drop 0th/energy coefficient), then mel-cepstral distortion.
    tc, gc = t[1:], g[1:]
    D, wp = librosa.sequence.dtw(X=tc, Y=gc, metric="euclidean")
    wp = np.array(wp)
    diffs = tc[:, wp[:, 0]] - gc[:, wp[:, 1]]
    sq = np.sum(diffs**2, axis=0)
    mcd = (10.0 / np.log(10)) * np.sqrt(2.0) * float(np.mean(np.sqrt(sq + 1e-8)))
    return min(4.0, mcd / 10.0)


def _prosody_distance(t: dict[str, float], g: dict[str, float]) -> float:
    def rel(key: str, floor: float) -> float:
        tv, gv = t.get(key, 0.0), g.get(key, 0.0)
        base = max(abs(tv), floor)
        return min(1.5, abs(tv - gv) / base)

    return float(0.5 * rel("voiced_ratio", 0.1) + 0.5 * rel("rms_mean", 1e-3))


def _asr_distance(reference_text: str, gen_path: str, size: str) -> float:
    import jiwer

    hyp = transcribe(gen_path, size=size)
    if not reference_text.strip():
        return 0.0
    transform = jiwer.Compose(
        [jiwer.ToLowerCase(), jiwer.RemovePunctuation(), jiwer.RemoveMultipleSpaces(), jiwer.Strip()]
    )
    try:
        wer = jiwer.wer(reference_text, hyp, truth_transform=transform, hypothesis_transform=transform)
    except Exception:  # noqa: BLE001
        wer = 1.0
    return float(min(1.5, wer))


def composite_loss(
    *,
    gen_path: str,
    target: AudioFeatures,
    enabled: dict[str, bool],
    weights: dict[str, float],
    eval_text: str = "",
    asr_size: str = "small",
) -> tuple[float, dict[str, float]]:
    """Return (weighted_total, per-term components). Lower is better."""
    gen = extract_features(gen_path, enabled)
    comps: dict[str, float] = {}

    if enabled.get("speaker") and target.embedding is not None and gen.embedding is not None:
        comps["speaker"] = _speaker_distance(target.embedding, gen.embedding)
    if enabled.get("pitch") and target.f0 and gen.f0:
        comps["pitch"] = _pitch_distance(target.f0, gen.f0)
    if enabled.get("mcd") and target.mfcc is not None and gen.mfcc is not None:
        comps["mcd"] = _mcd_distance(target.mfcc, gen.mfcc)
    if enabled.get("prosody") and target.rate and gen.rate:
        comps["prosody"] = _prosody_distance(target.rate, gen.rate)
    if enabled.get("asr"):
        try:
            comps["asr"] = _asr_distance(eval_text, gen_path, asr_size)
        except Exception as e:  # noqa: BLE001
            log_event("train.loss.asr.skip", f"ASR scoring failed: {e}", level="warning")

    used_w = {k: max(0.0, float(weights.get(k, DEFAULT_WEIGHTS.get(k, 0.0)))) for k in comps}
    total_w = sum(used_w.values()) or 1.0
    total = sum(comps[k] * used_w[k] for k in comps) / total_w
    return float(total), comps
