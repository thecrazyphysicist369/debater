"""Defaults and merge helpers for per-profile voice metadata.json."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

# --- XTTS (Coqui) — see TTS/tts/models/xtts.py synthesize / inference ---
DEFAULT_XTTS_CREATION = {
    # Passed to clone_voice / get_conditioning_latents via synthesize → voice_settings
    "gpt_cond_len": 6,
    "gpt_cond_chunk_len": 6,
    "max_ref_len": 30,
    "sound_norm_refs": False,
    # Chunk long reference WAVs (seconds per segment file)
    "segment_seconds": 28,
}

DEFAULT_XTTS_SYNTHESIS = {
    "language": "en",
    "temperature": 0.75,
    "length_penalty": 1.0,
    "repetition_penalty": 10.0,
    "top_k": 50,
    "top_p": 0.85,
    "speed": 1.0,
    # Coqui high-level API (pysbd sentence chunks); XTTS model also has enable_text_splitting for tokenizer splits.
    "split_sentences": True,
    "enable_text_splitting": False,
    "do_sample": True,
    "num_beams": 1,
}

# --- StyleTTS2 — see styletts2/tts.py inference / long_inference ---
DEFAULT_STYLETTS_CREATION: dict[str, Any] = {}

DEFAULT_STYLETTS_SYNTHESIS = {
    "output_sample_rate": 24000,
    "alpha": 0.3,
    "beta": 0.7,
    "diffusion_steps": 5,
    "embedding_scale": 1.0,
    # Used only for long text paths inside StyleTTS2
    "long_t": 0.7,
}


def default_creation(engine: str) -> dict[str, Any]:
    if engine == "styletts2":
        return copy.deepcopy(DEFAULT_STYLETTS_CREATION)
    return copy.deepcopy(DEFAULT_XTTS_CREATION)


def default_synthesis(engine: str) -> dict[str, Any]:
    if engine == "styletts2":
        return copy.deepcopy(DEFAULT_STYLETTS_SYNTHESIS)
    return copy.deepcopy(DEFAULT_XTTS_SYNTHESIS)


def merge_defaults(engine: str, bucket: str, overrides: dict[str, Any] | None) -> dict[str, Any]:
    if bucket == "creation":
        base = default_creation(engine)
    else:
        base = default_synthesis(engine)
    if overrides:
        base.update({k: v for k, v in overrides.items() if v is not None})
    return base


def load_metadata(voice_dir: Path) -> dict[str, Any]:
    p = voice_dir / "metadata.json"
    if not p.is_file():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_metadata(voice_dir: Path, data: dict[str, Any]) -> None:
    path = voice_dir / "metadata.json"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def ensure_metadata_defaults(meta: dict[str, Any], engine: str) -> dict[str, Any]:
    """Mutates and returns meta with nested creation_params / synthesis_params / tags."""
    meta.setdefault("tags", [])
    meta.setdefault("creation_params", {})
    meta.setdefault("synthesis_params", {})
    cp = meta["creation_params"].setdefault(engine, {})
    sp = meta["synthesis_params"].setdefault(engine, {})
    merged_c = merge_defaults(engine, "creation", cp)
    merged_s = merge_defaults(engine, "synthesis", sp)
    meta["creation_params"][engine] = merged_c
    meta["synthesis_params"][engine] = merged_s
    return meta


def inference_kwargs_for_engine(meta: dict[str, Any], engine: str) -> dict[str, Any]:
    """Merge creation + synthesis knobs for TTS (segment_seconds excluded — reference prep only)."""
    ensure_metadata_defaults(meta, engine)
    cp = meta.get("creation_params", {}).get(engine, {})
    sp = meta.get("synthesis_params", {}).get(engine, {})
    if engine == "xtts":
        out: dict[str, Any] = {}
        for k in ("gpt_cond_len", "gpt_cond_chunk_len", "max_ref_len", "sound_norm_refs"):
            if k in cp:
                out[k] = cp[k]
        out.update(sp)
        return out
    return dict(sp)


_LOSS_LABELS = {
    "speaker": "Speaker similarity (identity / timbre / accent)",
    "pitch": "Pitch / F0 match (intonation)",
    "mcd": "Spectral match (MCD)",
    "prosody": "Prosody (rate / energy)",
    "asr": "Intelligibility (ASR WER)",
}


def training_defaults_payload() -> dict[str, Any]:
    """Defaults + search-space metadata for the Voice Lab training UI."""
    from .voice_optimize.losses import DEFAULT_WEIGHTS, TERMS
    from .voice_optimize.search import (
        DEFAULT_EVAL_TEXT,
        _STYLETTS_SPECS,
        _XTTS_SPECS,
    )

    def _specs(lst: list[Any]) -> list[dict[str, Any]]:
        return [
            {"name": s.name, "kind": s.kind, "min": s.low, "max": s.high, "bucket": s.bucket}
            for s in lst
        ]

    return {
        "strategies": [
            {"value": "tpe", "label": "TPE (Bayesian)"},
            {"value": "cmaes", "label": "CMA-ES"},
            {"value": "random", "label": "Random search"},
            {"value": "grid", "label": "Grid search"},
        ],
        "loss_terms": [
            {
                "key": t,
                "label": _LOSS_LABELS.get(t, t),
                "weight": DEFAULT_WEIGHTS.get(t, 0.0),
                "enabled": DEFAULT_WEIGHTS.get(t, 0.0) > 0,
            }
            for t in TERMS
        ],
        "optimize": {
            "strategy": "tpe",
            "iterations": 60,
            "patience": 0,
            "samples_per_trial": 2,
            "seed": 1234,
            "asr_size": "small",
            "holdout_frac": 0.3,
        },
        "finetune": {
            "epochs": 6,
            "batch_size": 3,
            "grad_accum": 8,
            "learning_rate": 5e-6,
        },
        "eval_text": DEFAULT_EVAL_TEXT,
        "space": {"xtts": _specs(_XTTS_SPECS), "styletts2": _specs(_STYLETTS_SPECS)},
    }


def public_defaults_payload() -> dict[str, Any]:
    return {
        "xtts": {
            "creation": DEFAULT_XTTS_CREATION,
            "synthesis": DEFAULT_XTTS_SYNTHESIS,
            "docs": {
                "creation": "Reference conditioning: gpt_cond_len / chunk_len cap GPT latents; max_ref_len caps "
                "seconds loaded per reference chunk; segment_seconds splits long WAVs for XTTS.",
                "synthesis": "Inference knobs mirror XTTS inference(): temperature, top_k/top_p, speed, "
                "enable_text_splitting, repetition_penalty, length_penalty.",
            },
        },
        "styletts2": {
            "creation": DEFAULT_STYLETTS_CREATION,
            "synthesis": DEFAULT_STYLETTS_SYNTHESIS,
            "docs": {
                "synthesis": "alpha/beta blend style vs reference; diffusion_steps quality vs speed; "
                "embedding_scale emotion vs neutrality; long_t for long-form consistency.",
            },
        },
        "training": training_defaults_payload(),
    }
