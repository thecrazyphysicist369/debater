"""Apply the best parameters from a run into the profile and render preview.wav.

Kept DB-free so it can run inside the worker thread (mirrors the logic in
routers/voices._render_voice_preview without the SQLAlchemy profile object).
"""
from __future__ import annotations

from pathlib import Path
from urllib.parse import quote
from typing import Any

from ...config import (
    normalize_preview_language,
    preview_text_for_language,
    xtts_language_for_preview,
)
from ..runtime_log import log_event
from ..voice_metadata import (
    ensure_metadata_defaults,
    inference_kwargs_for_engine,
    load_metadata,
    save_metadata,
    set_provenance,
)

_XTTS_CREATION_KEYS = {
    "gpt_cond_len",
    "gpt_cond_chunk_len",
    "max_ref_len",
    "sound_norm_refs",
    "segment_seconds",
}


def preview_url_for(name: str) -> str:
    return f"/voice-samples/{quote(name, safe='')}/preview.wav"


def apply_best_params(
    voice_dir: Path,
    engine: str,
    best_params: dict[str, Any] | None,
    *,
    preview_language: str | None = None,
    provenance_method: str | None = None,
    optimizer: str | None = None,
) -> dict[str, Any]:
    meta = load_metadata(voice_dir)
    ensure_metadata_defaults(meta, engine)
    if preview_language:
        meta["preview_language"] = normalize_preview_language(preview_language)
    cp = meta["creation_params"].setdefault(engine, {})
    sp = meta["synthesis_params"].setdefault(engine, {})
    for k, v in (best_params or {}).items():
        if engine == "xtts" and k in _XTTS_CREATION_KEYS:
            cp[k] = v
        else:
            sp[k] = v
    ensure_metadata_defaults(meta, engine)
    if provenance_method:
        set_provenance(meta, provenance_method, optimizer=optimizer)
    save_metadata(voice_dir, meta)
    return meta


def render_preview(voice_dir: Path, engine: str, sample_path: str, meta: dict[str, Any]) -> Path:
    preview_lang = normalize_preview_language(meta.get("preview_language"))
    text = preview_text_for_language(preview_lang)
    kwargs = inference_kwargs_for_engine(meta, engine)
    out = voice_dir / "preview.wav"
    log_event("train.apply.preview", f"Rendering preview for '{voice_dir.name}' with best params")
    if engine == "xtts":
        from ..tts_xtts import synthesize

        kwargs["language"] = xtts_language_for_preview(preview_lang)
        synthesize(text, sample_path, str(out), **kwargs)
    else:
        from ..tts_styletts import synthesize

        synthesize(text, sample_path, str(out), **kwargs)
    return out
