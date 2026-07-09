import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..database import get_db
from ..models import VoiceProfile
from ..config import (
    VOICES_DIR,
    normalize_preview_language,
    preview_text_for_language,
    xtts_language_for_preview,
)
from ..schemas import VoiceProfileResponse, VoiceProfileDetail, VoiceProfileUpdate
from ..services.runtime_log import log_event
from ..services.voice_metadata import (
    ensure_metadata_defaults,
    inference_kwargs_for_engine,
    load_metadata,
    merge_defaults,
    provenance_payload,
    public_defaults_payload,
    save_metadata,
    set_provenance,
)

ALLOWED_AUDIO_EXTENSIONS = {
    ".wav",
    ".mp3",
    ".ogg",
    ".opus",
    ".m4a",
    ".aac",
    ".webm",
    ".mp4",
    ".mpeg",
    ".mpg",
}

router = APIRouter()


def _preview_file(voice_dir: Path) -> Path:
    return voice_dir / "preview.wav"


def _preview_rel_url(profile_name: str) -> str:
    return f"/voice-samples/{quote(profile_name, safe='')}/preview.wav"


def _parse_optional_json(raw: str | None, label: str) -> dict:
    if raw is None or not str(raw).strip():
        return {}
    try:
        out = json.loads(raw)
        if out is None:
            return {}
        if not isinstance(out, dict):
            raise HTTPException(status_code=400, detail=f"{label} must be a JSON object")
        return out
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"Invalid {label} JSON: {e}") from e


def _rewrite_paths_after_rename(meta: dict, old_root: Path, new_root: Path) -> None:
    def fix(p: str) -> str:
        try:
            op = Path(p)
            rel = op.relative_to(old_root.resolve())
            return str((new_root / rel).resolve())
        except (ValueError, OSError):
            return p

    refs = meta.get("reference_wavs")
    if isinstance(refs, list):
        meta["reference_wavs"] = [fix(r) if isinstance(r, str) else r for r in refs]


async def _render_voice_preview(profile: VoiceProfile, voice_dir: Path, meta: dict) -> Path:
    """Write preview.wav using merged inference kwargs from metadata."""
    ensure_metadata_defaults(meta, profile.engine)
    preview_lang = normalize_preview_language(meta.get("preview_language"))
    meta["preview_language"] = preview_lang
    preview_text = preview_text_for_language(preview_lang)
    kwargs = inference_kwargs_for_engine(meta, profile.engine)
    out_path = _preview_file(voice_dir)
    prev = out_path.exists()
    log_event(
        "voice.preview.render",
        f"Rendering preview for '{profile.name}' ({profile.engine}, lang={preview_lang}), replace={prev}",
    )
    try:
        if profile.engine == "voicebox":
            from ..services.tts_voicebox import synthesize_async

            vb_id = meta.get("voicebox_profile_id")
            if not vb_id:
                raise ValueError("VoiceBox profile id missing from metadata")
            cp = meta.get("creation_params", {}).get("voicebox", {})
            lang = cp.get("language") or preview_lang
            if lang in ("hi", "hin", "hindi"):
                lang = "hi"
            elif lang not in ("en", "hi"):
                lang = preview_lang if preview_lang in ("en", "hi") else "en"
            await synthesize_async(
                preview_text,
                vb_id,
                str(out_path),
                meta=meta,
                language=lang,
            )
        elif profile.engine == "xtts":
            from ..services.tts_xtts import synthesize

            kwargs["language"] = xtts_language_for_preview(preview_lang)
            synthesize(preview_text, profile.sample_path, str(out_path), **kwargs)
        else:
            from ..services.tts_styletts import synthesize as synth_style
            from ..services.tts_xtts import synthesize as synth_xtts

            try:
                synth_style(preview_text, profile.sample_path, str(out_path), **kwargs)
            except Exception as style_err:
                log_event(
                    "voice.preview.fallback",
                    f"StyleTTS2 failed for '{profile.name}', falling back to XTTS: {style_err}",
                    level="warning",
                )
                xtts_kwargs = inference_kwargs_for_engine(meta, "xtts")
                xtts_kwargs["language"] = xtts_language_for_preview(preview_lang)
                synth_xtts(preview_text, profile.sample_path, str(out_path), **xtts_kwargs)
    except Exception:
        if out_path.is_file():
            try:
                out_path.unlink()
            except OSError:
                pass
        raise
    meta["preview_generated_at"] = datetime.utcnow().isoformat()
    meta["preview_text_hash"] = str(len(preview_text))
    return out_path


def _voice_response_row(profile: VoiceProfile) -> VoiceProfileResponse:
    vd = VOICES_DIR / profile.name
    meta = load_metadata(vd)
    tags = meta.get("tags") if isinstance(meta.get("tags"), list) else []
    tags = [str(t) for t in tags]
    preview_url = _preview_rel_url(profile.name) if _preview_file(vd).is_file() else None
    preview_lang = normalize_preview_language(meta.get("preview_language"))
    prov = provenance_payload(meta, vd)
    return VoiceProfileResponse(
        id=profile.id,
        name=profile.name,
        engine=profile.engine,
        sample_path=profile.sample_path,
        created_at=profile.created_at,
        preview_audio_url=preview_url,
        tags=tags,
        preview_language=preview_lang,
        **prov,
    )


@router.get("/defaults")
async def voice_engine_defaults():
    return public_defaults_payload()


@router.post("/transcribe-sample")
async def transcribe_voice_sample(
    file: UploadFile = File(...),
    language: str | None = Form(None),
    whisper_model: str = Form("turbo"),
):
    """Auto-transcribe a voice sample via embedded VoiceBox Whisper."""
    from ..services.tts_voicebox import is_available, transcribe_audio

    if not is_available():
        raise HTTPException(status_code=503, detail="VoiceBox is not available. Install VoiceBox dependencies.")

    ext = (os.path.splitext(file.filename or "")[1] or ".wav").lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported audio format: {ext}")

    tmp_dir = VOICES_DIR / "_transcribe_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    raw_path = tmp_dir / f"sample{ext}"
    try:
        content = await file.read()
        with open(raw_path, "wb") as f:
            f.write(content)
        wav_path = tmp_dir / "sample.wav"
        if ext == ".wav":
            shutil.copy(raw_path, wav_path)
        else:
            from ..services.ffmpeg_audio import convert_audio_to_wav

            convert_audio_to_wav(raw_path, wav_path)
        text = await transcribe_audio(wav_path, language=language, model=whisper_model)
        return {"text": text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {e}") from e
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@router.post("/", response_model=VoiceProfileResponse)
async def create_voice(
    name: str = Form(...),
    engine: str = Form("xtts"),
    file: UploadFile = File(...),
    preview_language: str = Form("en"),
    creation_method: str = Form("quick"),
    optimizer: str | None = Form(None),
    creation_params_json: str | None = Form(None),
    synthesis_params_json: str | None = Form(None),
    reference_text: str | None = Form(None),
    reference_text_mode: str = Form("manual"),
    db: AsyncSession = Depends(get_db),
):
    log_event("voice.upload.start", f"Voice upload started for '{name}' using engine '{engine}'")
    if engine not in ("xtts", "styletts2", "voicebox"):
        raise HTTPException(status_code=400, detail="Engine must be 'xtts', 'styletts2', or 'voicebox'")

    existing = await db.execute(select(VoiceProfile).where(VoiceProfile.name == name))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail=f"Voice profile '{name}' already exists")

    creation_over = _parse_optional_json(creation_params_json, "creation_params")
    synthesis_over = _parse_optional_json(synthesis_params_json, "synthesis_params")

    nested_creation = None
    if isinstance(creation_over.get(engine), dict):
        nested_creation = creation_over[engine]

    voice_dir = VOICES_DIR / name
    voice_dir.mkdir(parents=True, exist_ok=True)

    ext = (os.path.splitext(file.filename)[1] or ".wav").lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported voice sample format '{ext}'. "
                "Use wav, mp3, ogg, opus, m4a, aac, webm, mp4, or mpeg/mpg."
            ),
        )
    raw_path = voice_dir / f"raw{ext}"
    sample_path = voice_dir / "sample.wav"

    content = await file.read()
    with open(raw_path, "wb") as f:
        f.write(content)
    log_event("voice.upload.saved", f"Saved raw voice sample to {raw_path}")

    try:
        if ext == ".wav":
            with open(raw_path, "rb") as src, open(sample_path, "wb") as dst:
                dst.write(src.read())
        else:
            from ..services.ffmpeg_audio import convert_audio_to_wav, get_ffmpeg_executable

            ffmpeg_used = get_ffmpeg_executable()
            log_event("voice.upload.ffmpeg", f"Decoding with ffmpeg: {ffmpeg_used}")
            convert_audio_to_wav(raw_path, sample_path)
        log_event("voice.upload.converted", f"Normalized voice sample to {sample_path}")

        if engine == "voicebox":
            reference_wavs = [str(sample_path.resolve())]
        else:
            from ..services.reference_audio import build_reference_wav_list

            cp_engine = merge_defaults(engine, "creation", nested_creation)
            seg_sec = None
            max_single = None
            if engine == "xtts":
                seg_sec = float(cp_engine.get("segment_seconds", 28))
                max_single = float(cp_engine.get("max_ref_len", 30))

            reference_wavs = build_reference_wav_list(
                voice_dir,
                sample_path,
                segment_seconds=seg_sec,
                max_single_ref_sec=max_single,
            )
    except HTTPException:
        raise
    except Exception as e:
        log_event("voice.upload.failed", f"Failed to convert voice sample: {e}", level="error")
        hint = str(e).strip()
        if len(hint) > 400:
            hint = hint[:400] + "…"
        shutil.rmtree(voice_dir, ignore_errors=True)
        raise HTTPException(
            status_code=400,
            detail=(
                "Failed to decode or convert this audio file. "
                "The backend uses ffmpeg from the `imageio-ffmpeg` package (no system PATH required). "
                f"If this persists: {hint}"
            ),
        ) from e

    preview_lang = normalize_preview_language(preview_language)

    meta: dict = {
        "name": name,
        "engine": engine,
        "created_at": datetime.utcnow().isoformat(),
        "reference_wavs": reference_wavs,
        "tags": [],
        "preview_language": preview_lang,
    }
    if creation_over:
        for eng, payload in creation_over.items():
            if eng in ("xtts", "styletts2", "voicebox") and isinstance(payload, dict):
                meta.setdefault("creation_params", {}).setdefault(eng, {}).update(payload)
    if synthesis_over:
        for eng, payload in synthesis_over.items():
            if eng in ("xtts", "styletts2", "voicebox") and isinstance(payload, dict):
                meta.setdefault("synthesis_params", {}).setdefault(eng, {}).update(payload)

    ensure_metadata_defaults(meta, engine)

    if engine == "voicebox":
        from ..services.tts_voicebox import create_mirrored_profile, is_available, transcribe_audio

        if not is_available():
            shutil.rmtree(voice_dir, ignore_errors=True)
            raise HTTPException(
                status_code=503,
                detail="VoiceBox backend is not available. Install VoiceBox Python dependencies (see README).",
            )
        if creation_method != "quick":
            shutil.rmtree(voice_dir, ignore_errors=True)
            raise HTTPException(status_code=400, detail="Optimize/Fine-tune is not supported for VoiceBox profiles")

        cp_vb = meta.get("creation_params", {}).get("voicebox", {})
        ref_text = (reference_text or cp_vb.get("reference_text") or "").strip()
        if reference_text_mode == "transcribe":
            if not ref_text:
                whisper_model = cp_vb.get("whisper_model") or "turbo"
                lang = cp_vb.get("language") or preview_lang
                try:
                    ref_text = await transcribe_audio(sample_path, language=lang, model=whisper_model)
                except Exception as e:
                    shutil.rmtree(voice_dir, ignore_errors=True)
                    raise HTTPException(status_code=400, detail=f"Auto-transcription failed: {e}") from e
        elif not ref_text:
            shutil.rmtree(voice_dir, ignore_errors=True)
            raise HTTPException(
                status_code=400,
                detail="Reference text is required for VoiceBox cloning (enter manually or use auto-transcribe).",
            )
        cp_vb["reference_text"] = ref_text
        meta["creation_params"]["voicebox"] = cp_vb
        meta["reference_text"] = ref_text

        default_engine = cp_vb.get("default_engine") or "qwen"
        vb_language = cp_vb.get("language") or preview_lang
        if vb_language == "hi":
            vb_language = "hi"
        elif vb_language not in (
            "zh", "en", "ja", "ko", "de", "fr", "ru", "pt", "es", "it",
            "he", "ar", "da", "el", "fi", "hi", "ms", "nl", "no", "pl", "sv", "sw", "tr",
        ):
            vb_language = "en"

        vb_profile_id: str | None = None
        try:
            vb_profile_id = await create_mirrored_profile(
                name=name,
                sample_wav=sample_path,
                reference_text=ref_text,
                language=vb_language,
                default_engine=default_engine,
                description=(cp_vb.get("description") or "").strip() or None,
                personality=(cp_vb.get("personality") or "").strip() or None,
            )
            meta["voicebox_profile_id"] = vb_profile_id
            sp_vb = meta.get("synthesis_params", {}).get("voicebox", {})
            effects = sp_vb.get("effects_chain")
            if effects:
                from ..services.tts_voicebox import update_mirrored_profile

                await update_mirrored_profile(
                    vb_profile_id,
                    name=name,
                    language=vb_language,
                    default_engine=default_engine,
                    description=(cp_vb.get("description") or "").strip() or None,
                    personality=(cp_vb.get("personality") or "").strip() or None,
                    effects_chain=effects,
                )
        except Exception as e:
            if vb_profile_id:
                from ..services.tts_voicebox import delete_mirrored_profile

                try:
                    await delete_mirrored_profile(vb_profile_id)
                except Exception as cleanup_err:
                    log_event(
                        "voicebox.profile.cleanup.failed",
                        f"Could not delete mirrored profile {vb_profile_id}: {cleanup_err}",
                        level="warning",
                    )
            log_event("voicebox.profile.create.failed", str(e), level="error")
            shutil.rmtree(voice_dir, ignore_errors=True)
            raise HTTPException(status_code=500, detail=f"VoiceBox profile creation failed: {e}") from e

    set_provenance(meta, creation_method, optimizer=optimizer)

    profile = VoiceProfile(
        name=name,
        engine=engine,
        sample_path=str(sample_path),
        created_at=datetime.utcnow(),
    )
    db.add(profile)
    await db.commit()
    await db.refresh(profile)

    try:
        save_metadata(voice_dir, meta)
        await _render_voice_preview(profile, voice_dir, meta)
        save_metadata(voice_dir, meta)
    except Exception as e:
        log_event("voice.preview.failed", f"Preview failed for '{name}': {e}", level="error")
        if engine == "voicebox" and meta.get("voicebox_profile_id"):
            from ..services.tts_voicebox import delete_mirrored_profile

            try:
                await delete_mirrored_profile(meta.get("voicebox_profile_id"))
            except Exception as cleanup_err:
                log_event(
                    "voicebox.profile.cleanup.failed",
                    f"Could not delete mirrored profile after preview failure: {cleanup_err}",
                    level="warning",
                )
        await db.delete(profile)
        await db.commit()
        shutil.rmtree(voice_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"Preview generation failed: {str(e)}") from e

    log_event("voice.upload.done", f"Voice profile '{name}' created successfully")
    return _voice_response_row(profile)


@router.get("/", response_model=list[VoiceProfileResponse])
async def list_voices(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(VoiceProfile).order_by(VoiceProfile.name))
    profiles = result.scalars().all()
    return [_voice_response_row(p) for p in profiles]


@router.get("/{voice_id}", response_model=VoiceProfileDetail)
async def get_voice(voice_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(VoiceProfile).where(VoiceProfile.id == voice_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Voice profile not found")
    vd = VOICES_DIR / profile.name
    meta = load_metadata(vd)
    ensure_metadata_defaults(meta, profile.engine)
    row = _voice_response_row(profile)
    return VoiceProfileDetail(
        **row.model_dump(),
        creation_params=meta.get("creation_params") or {},
        synthesis_params=meta.get("synthesis_params") or {},
    )


@router.patch("/{voice_id}", response_model=VoiceProfileDetail)
async def update_voice(
    voice_id: int,
    body: VoiceProfileUpdate,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(VoiceProfile).where(VoiceProfile.id == voice_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Voice profile not found")

    voice_dir = VOICES_DIR / profile.name
    meta = load_metadata(voice_dir)
    ensure_metadata_defaults(meta, profile.engine)

    snap_syn = json.dumps(meta.get("synthesis_params"), sort_keys=True, default=str)
    snap_cre = json.dumps(meta.get("creation_params"), sort_keys=True, default=str)
    snap_preview_lang = normalize_preview_language(meta.get("preview_language"))

    if body.name is not None and body.name != profile.name:
        new_dir = VOICES_DIR / body.name
        if new_dir.exists():
            raise HTTPException(status_code=400, detail=f"A folder named '{body.name}' already exists")
        old_dir = VOICES_DIR / profile.name
        old_dir.rename(new_dir)
        voice_dir = new_dir
        profile.name = body.name
        profile.sample_path = str(voice_dir / "sample.wav")
        meta["name"] = body.name
        _rewrite_paths_after_rename(meta, old_dir, new_dir)

    if body.tags is not None:
        meta["tags"] = list(body.tags)

    if body.preview_language is not None:
        meta["preview_language"] = normalize_preview_language(body.preview_language)

    if body.creation_params:
        for eng, payload in body.creation_params.items():
            if eng not in ("xtts", "styletts2", "voicebox") or not isinstance(payload, dict):
                continue
            meta.setdefault("creation_params", {}).setdefault(eng, {}).update(payload)

    if body.synthesis_params:
        for eng, payload in body.synthesis_params.items():
            if eng not in ("xtts", "styletts2", "voicebox") or not isinstance(payload, dict):
                continue
            meta.setdefault("synthesis_params", {}).setdefault(eng, {}).update(payload)

    ensure_metadata_defaults(meta, profile.engine)

    if profile.engine == "voicebox" and meta.get("voicebox_profile_id"):
        from ..services.tts_voicebox import update_mirrored_profile

        cp_vb = meta.get("creation_params", {}).get("voicebox", {})
        try:
            await update_mirrored_profile(
                meta["voicebox_profile_id"],
                name=profile.name,
                language=cp_vb.get("language") or "en",
                default_engine=cp_vb.get("default_engine") or "qwen",
                description=(cp_vb.get("description") or "").strip() or None,
                personality=(cp_vb.get("personality") or "").strip() or None,
                effects_chain=meta.get("synthesis_params", {}).get("voicebox", {}).get("effects_chain"),
            )
        except Exception as e:
            log_event("voicebox.profile.update.failed", str(e), level="warning")

    new_syn = json.dumps(meta.get("synthesis_params"), sort_keys=True, default=str)
    new_cre = json.dumps(meta.get("creation_params"), sort_keys=True, default=str)
    new_preview_lang = normalize_preview_language(meta.get("preview_language"))
    need_regen = (
        (new_syn != snap_syn)
        or (new_cre != snap_cre)
        or (new_preview_lang != snap_preview_lang)
    )

    if need_regen and profile.engine == "xtts" and new_cre != snap_cre:
        from ..services.reference_audio import build_reference_wav_list

        cp = merge_defaults("xtts", "creation", meta["creation_params"].get("xtts"))
        sample_p = Path(profile.sample_path)
        if sample_p.is_file():
            meta["reference_wavs"] = build_reference_wav_list(
                voice_dir,
                sample_p,
                segment_seconds=float(cp.get("segment_seconds", 28)),
                max_single_ref_sec=float(cp.get("max_ref_len", 30)),
            )

    save_metadata(voice_dir, meta)

    if need_regen:
        prev = _preview_file(voice_dir)
        if prev.is_file():
            try:
                prev.unlink()
            except OSError:
                pass
        try:
            await _render_voice_preview(profile, voice_dir, meta)
            save_metadata(voice_dir, meta)
        except Exception as e:
            log_event("voice.patch.preview.failed", str(e), level="error")
            raise HTTPException(status_code=500, detail=f"Regenerating preview failed: {e}") from e

    await db.commit()
    await db.refresh(profile)

    row = _voice_response_row(profile)
    return VoiceProfileDetail(
        **row.model_dump(),
        creation_params=meta.get("creation_params") or {},
        synthesis_params=meta.get("synthesis_params") or {},
    )


@router.post("/{voice_id}/preview/regenerate")
async def regenerate_preview(voice_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(VoiceProfile).where(VoiceProfile.id == voice_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Voice profile not found")
    voice_dir = VOICES_DIR / profile.name
    meta = load_metadata(voice_dir)
    ensure_metadata_defaults(meta, profile.engine)
    prev = _preview_file(voice_dir)
    if prev.is_file():
        try:
            prev.unlink()
        except OSError:
            pass
    try:
        await _render_voice_preview(profile, voice_dir, meta)
        save_metadata(voice_dir, meta)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTS failed: {str(e)}") from e
    return {"preview_audio_url": _preview_rel_url(profile.name)}


@router.delete("/{voice_id}")
async def delete_voice(voice_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(VoiceProfile).where(VoiceProfile.id == voice_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Voice profile not found")

    voice_dir = VOICES_DIR / profile.name
    meta = load_metadata(voice_dir) if voice_dir.exists() else {}
    if voice_dir.exists():
        if profile.engine == "voicebox" and meta.get("voicebox_profile_id"):
            from ..services.tts_voicebox import delete_mirrored_profile

            try:
                await delete_mirrored_profile(meta.get("voicebox_profile_id"))
            except Exception as e:
                log_event("voicebox.profile.delete.failed", str(e), level="warning")
        shutil.rmtree(voice_dir)

    await db.delete(profile)
    await db.commit()
    return {"status": "deleted"}
