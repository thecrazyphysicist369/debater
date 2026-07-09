"""Adapter around the embedded VoiceBox backend for profile mirroring and TTS."""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from .runtime_log import log_event
from .voicebox_runtime import ensure_initialized, get_init_error, voicebox_source_present

# Cloned-voice engines only (no Kokoro / Qwen CustomVoice presets).
CLONING_ENGINES: dict[str, str] = {
    "qwen": "Qwen3-TTS",
    "luxtts": "LuxTTS",
    "chatterbox": "Chatterbox Multilingual",
    "chatterbox_turbo": "Chatterbox Turbo",
    "tada": "HumeAI TADA",
}

VOICEBOX_LANGUAGES: list[dict[str, str]] = [
    {"value": "en", "label": "English"},
    {"value": "hi", "label": "Hindi"},
    {"value": "zh", "label": "Chinese"},
    {"value": "ja", "label": "Japanese"},
    {"value": "ko", "label": "Korean"},
    {"value": "de", "label": "German"},
    {"value": "fr", "label": "French"},
    {"value": "ru", "label": "Russian"},
    {"value": "pt", "label": "Portuguese"},
    {"value": "es", "label": "Spanish"},
    {"value": "it", "label": "Italian"},
    {"value": "he", "label": "Hebrew"},
    {"value": "ar", "label": "Arabic"},
    {"value": "da", "label": "Danish"},
    {"value": "el", "label": "Greek"},
    {"value": "fi", "label": "Finnish"},
    {"value": "ms", "label": "Malay"},
    {"value": "nl", "label": "Dutch"},
    {"value": "no", "label": "Norwegian"},
    {"value": "pl", "label": "Polish"},
    {"value": "sv", "label": "Swedish"},
    {"value": "sw", "label": "Swahili"},
    {"value": "tr", "label": "Turkish"},
]

_SIZE_ENGINES = {"qwen", "tada"}

_loaded_engine: str | None = None
_loaded_model_size: str | None = None
_loading = False
_error: str | None = None


def is_available() -> bool:
    if not voicebox_source_present():
        return False
    try:
        if not ensure_initialized():
            return False
        from backend.backends import TTS_ENGINES  # noqa: F401

        return True
    except Exception:
        return False


def get_status() -> dict:
    base = {
        "engine": "voicebox",
        "available": is_available(),
        "loaded": _loaded_engine is not None,
        "loading": _loading,
        "error": _error or get_init_error(),
        "loaded_sub_engine": _loaded_engine,
        "loaded_model_size": _loaded_model_size,
        "cloning_engines": list(CLONING_ENGINES.keys()),
    }
    if not is_available():
        return base
    try:
        from backend.backends import get_tts_backend_for_engine

        sub = _loaded_engine or "qwen"
        backend = get_tts_backend_for_engine(sub)
        base["sub_engine_loaded"] = backend.is_loaded()
    except Exception as exc:
        base["sub_engine_loaded"] = False
        base["sub_engine_error"] = str(exc)
    return base


def effects_registry_payload() -> dict[str, Any]:
    if not ensure_initialized():
        return {}
    try:
        from backend.utils.effects import BUILTIN_PRESETS, EFFECT_REGISTRY

        effects = []
        for key, meta in EFFECT_REGISTRY.items():
            effects.append(
                {
                    "type": key,
                    "label": meta.get("label", key),
                    "description": meta.get("description", ""),
                    "params": meta.get("params", {}),
                }
            )
        presets = [
            {
                "key": k,
                "name": v.get("name", k),
                "description": v.get("description", ""),
                "effects_chain": v.get("effects_chain", []),
            }
            for k, v in BUILTIN_PRESETS.items()
        ]
        return {"effects": effects, "builtin_presets": presets}
    except Exception as exc:
        log_event("voicebox.effects.meta.failed", str(exc), level="warning")
        return {}


def public_engine_options() -> dict[str, Any]:
    return {
        "engines": [{"value": k, "label": v} for k, v in CLONING_ENGINES.items()],
        "languages": VOICEBOX_LANGUAGES,
        "model_sizes": [
            {"value": "1.7B", "label": "1.7B"},
            {"value": "0.6B", "label": "0.6B"},
            {"value": "1B", "label": "1B"},
            {"value": "3B", "label": "3B"},
        ],
        "whisper_models": [
            {"value": "turbo", "label": "Whisper Turbo (fast)"},
            {"value": "base", "label": "Whisper Base"},
            {"value": "small", "label": "Whisper Small"},
            {"value": "medium", "label": "Whisper Medium"},
            {"value": "large", "label": "Whisper Large"},
        ],
        **effects_registry_payload(),
    }


async def transcribe_audio(
    audio_path: str | Path,
    *,
    language: str | None = None,
    model: str = "turbo",
) -> str:
    if not ensure_initialized():
        raise RuntimeError(get_init_error() or "VoiceBox unavailable")

    from backend.services import transcribe

    whisper_model = transcribe.get_whisper_model()
    if not whisper_model.is_loaded() or whisper_model.model_size != model:
        await whisper_model.load_model_async(model)
    text = await whisper_model.transcribe(str(audio_path), language, model)
    return (text or "").strip()


async def create_mirrored_profile(
    *,
    name: str,
    sample_wav: Path,
    reference_text: str,
    language: str = "en",
    default_engine: str = "qwen",
    description: str | None = None,
    personality: str | None = None,
) -> str:
    """Create a cloned VoiceBox profile + sample. Returns profile UUID."""
    if not ensure_initialized():
        raise RuntimeError(get_init_error() or "VoiceBox unavailable")
    if default_engine not in CLONING_ENGINES:
        raise ValueError(f"Unsupported VoiceBox engine: {default_engine}")

    from backend.models import VoiceProfileCreate
    from backend.services import profiles as vb_profiles

    db = None
    try:
        from .voicebox_runtime import vb_session

        db = vb_session()
        create_data = VoiceProfileCreate(
            name=name,
            description=description,
            language=language,
            voice_type="cloned",
            default_engine=default_engine,
            personality=personality,
        )
        profile = await vb_profiles.create_profile(create_data, db)
        await vb_profiles.add_profile_sample(
            profile.id,
            str(sample_wav),
            reference_text.strip(),
            db,
        )
        log_event("voicebox.profile.created", f"Mirrored VoiceBox profile {profile.id} for '{name}'")
        return profile.id
    finally:
        if db is not None:
            db.close()


async def delete_mirrored_profile(profile_id: str | None) -> None:
    if not profile_id or not ensure_initialized():
        return
    from backend.services import profiles as vb_profiles

    db = None
    try:
        from .voicebox_runtime import vb_session

        db = vb_session()
        await vb_profiles.delete_profile(profile_id, db)
    finally:
        if db is not None:
            db.close()


async def update_mirrored_profile(
    profile_id: str,
    *,
    name: str,
    language: str,
    default_engine: str,
    description: str | None = None,
    personality: str | None = None,
    effects_chain: list[dict] | None = None,
) -> None:
    if not ensure_initialized():
        raise RuntimeError(get_init_error() or "VoiceBox unavailable")

    import json as _json
    from datetime import datetime

    from backend.models import VoiceProfileCreate
    from backend.services import profiles as vb_profiles
    from backend.database import VoiceProfile as DBVoiceProfile
    from backend.utils.effects import validate_effects_chain

    db = None
    try:
        from .voicebox_runtime import vb_session

        db = vb_session()
        await vb_profiles.update_profile(
            profile_id,
            VoiceProfileCreate(
                name=name,
                description=description,
                language=language,
                voice_type="cloned",
                default_engine=default_engine,
                personality=personality,
            ),
            db,
        )

        if effects_chain is not None:
            err = validate_effects_chain(effects_chain)
            if err:
                raise ValueError(err)
            row = db.query(DBVoiceProfile).filter_by(id=profile_id).first()
            if not row:
                raise ValueError(f"VoiceBox profile {profile_id} not found")
            row.effects_chain = _json.dumps(effects_chain)
            row.updated_at = datetime.utcnow()
            db.commit()
    finally:
        if db is not None:
            db.close()


async def preload(sub_engine: str = "qwen", model_size: str = "1.7B") -> None:
    global _loaded_engine, _loaded_model_size, _loading, _error
    if not ensure_initialized():
        raise RuntimeError(get_init_error() or "VoiceBox unavailable")
    if sub_engine not in CLONING_ENGINES:
        raise ValueError(f"Unknown VoiceBox sub-engine: {sub_engine}")

    _loading = True
    _error = None
    try:
        from backend.backends import engine_has_model_sizes, load_engine_model

        size = model_size if engine_has_model_sizes(sub_engine) else "default"
        await load_engine_model(sub_engine, size)
        _loaded_engine = sub_engine
        _loaded_model_size = size
        log_event("voicebox.model.loaded", f"Loaded {sub_engine} ({size})")
    except Exception as exc:
        _error = str(exc)
        raise
    finally:
        _loading = False


def _resolve_synthesis_kwargs(kwargs: dict[str, Any], meta: dict[str, Any]) -> dict[str, Any]:
    sp = (meta.get("synthesis_params") or {}).get("voicebox") or {}
    merged = {**sp, **{k: v for k, v in kwargs.items() if v is not None}}
    engine = merged.get("engine") or (meta.get("creation_params") or {}).get("voicebox", {}).get(
        "default_engine", "qwen"
    )
    merged["engine"] = engine
    if engine in _SIZE_ENGINES:
        merged.setdefault("model_size", "1.7B")
    else:
        merged.pop("model_size", None)
    merged.setdefault("language", meta.get("preview_language") or "en")
    merged.setdefault("max_chunk_chars", 800)
    merged.setdefault("crossfade_ms", 50)
    merged.setdefault("normalize", True)
    merged.setdefault("personality", False)
    return merged


async def synthesize_async(
    text: str,
    voicebox_profile_id: str,
    output_path: str,
    meta: dict[str, Any] | None = None,
    **overrides: Any,
) -> None:
    """Generate speech via embedded VoiceBox and write a WAV file."""
    if not ensure_initialized():
        raise RuntimeError(get_init_error() or "VoiceBox unavailable")

    meta = meta or {}
    params = _resolve_synthesis_kwargs(overrides, meta)
    engine = params["engine"]
    model_size = params.get("model_size") or "1.7B"

    from backend.backends import engine_has_model_sizes, engine_needs_trim, load_engine_model, get_tts_backend_for_engine
    from backend.services import profiles as vb_profiles
    from backend.utils.audio import normalize_audio, save_audio, trim_tts_output
    from backend.utils.chunked_tts import generate_chunked
    from backend.utils.effects import apply_effects

    db = None
    try:
        from .voicebox_runtime import vb_session

        db = vb_session()
        size = model_size if engine_has_model_sizes(engine) else "default"
        await load_engine_model(engine, size)

        voice_prompt = await vb_profiles.create_voice_prompt_for_profile(
            voicebox_profile_id,
            db,
            use_cache=True,
            engine=engine,
        )

        trim_fn = trim_tts_output if engine_needs_trim(engine) else None
        audio, sample_rate = await generate_chunked(
            get_tts_backend_for_engine(engine),
            text,
            voice_prompt,
            language=params.get("language", "en"),
            seed=params.get("seed"),
            instruct=params.get("instruct"),
            max_chunk_chars=int(params.get("max_chunk_chars", 800)),
            crossfade_ms=int(params.get("crossfade_ms", 50)),
            trim_fn=trim_fn,
        )

        effects_chain = params.get("effects_chain")
        if effects_chain:
            audio = apply_effects(audio, sample_rate, effects_chain)

        if params.get("normalize", True):
            audio = normalize_audio(audio)

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        save_audio(audio, output_path, sample_rate)
    finally:
        if db is not None:
            db.close()


def synthesize(
    text: str,
    _sample_path: str,
    output_path: str,
    meta: dict[str, Any] | None = None,
    voicebox_profile_id: str | None = None,
    **kwargs: Any,
) -> None:
    """Sync wrapper matching other TTS services (uses profile id from meta if omitted)."""
    meta = meta or {}
    vb_id = voicebox_profile_id or meta.get("voicebox_profile_id")
    if not vb_id:
        raise ValueError("voicebox_profile_id required for VoiceBox synthesis")

    asyncio.run(synthesize_async(text, vb_id, output_path, meta=meta, **kwargs))
