"""Build the optimization target from a speaker's real audio.

To avoid a trivial "match the exact reference" score, we hold out the tail of
the clip as the target and use the head as the cloning reference during the run.
Very short clips fall back to using the whole clip for both.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

from ..runtime_log import log_event
from .losses import AudioFeatures, extract_features

_MIN_SPLIT_SEC = 6.0
_MIN_TARGET_SEC = 2.5


@dataclass
class TargetBundle:
    reference_path: str  # used as cloning reference during the run
    target_path: str  # held-out real audio scored against
    features: AudioFeatures
    overlap: bool  # True if ref and target overlap (clip too short to split)


def prepare_target(
    sample_path: str,
    run_dir: Path,
    enabled: dict[str, bool],
    *,
    holdout_frac: float = 0.3,
) -> TargetBundle:
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    data, sr = sf.read(sample_path, dtype="float32")
    if data.ndim > 1:
        data = data.mean(axis=1)
    n = int(data.shape[0])
    dur = n / float(sr) if sr else 0.0

    ref_path = run_dir / "ref.wav"
    target_path = run_dir / "target.wav"

    holdout_frac = float(min(0.5, max(0.1, holdout_frac)))
    overlap = False
    if dur < _MIN_SPLIT_SEC:
        ref = data
        tgt = data
        overlap = True
    else:
        cut = int(n * (1.0 - holdout_frac))
        ref = data[:cut]
        tgt = data[cut:]
        if (len(tgt) / float(sr)) < _MIN_TARGET_SEC:
            tgt = data[-int(_MIN_TARGET_SEC * sr):]

    sf.write(str(ref_path), ref, sr)
    sf.write(str(target_path), tgt, sr)

    feats = extract_features(str(target_path), enabled)
    log_event(
        "train.target.ready",
        f"Target prepared (clip {dur:.1f}s, holdout={'shared' if overlap else f'{holdout_frac:.0%}'}).",
    )
    return TargetBundle(
        reference_path=str(ref_path.resolve()),
        target_path=str(target_path.resolve()),
        features=feats,
        overlap=overlap,
    )
