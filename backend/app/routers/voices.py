import os
import json
from datetime import datetime
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..database import get_db
from ..models import VoiceProfile
from ..config import VOICES_DIR, DEFAULT_VOICE_PREVIEW_TEXT
from ..schemas import VoiceProfileResponse
from ..services.runtime_log import log_event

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


@router.post("/", response_model=VoiceProfileResponse)
async def create_voice(
    name: str = Form(...),
    engine: str = Form("xtts"),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    log_event("voice.upload.start", f"Voice upload started for '{name}' using engine '{engine}'")
    if engine not in ("xtts", "styletts2"):
        raise HTTPException(status_code=400, detail="Engine must be 'xtts' or 'styletts2'")

    existing = await db.execute(select(VoiceProfile).where(VoiceProfile.name == name))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail=f"Voice profile '{name}' already exists")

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

    # Normalize all inputs to wav so XTTS/StyleTTS2 get a consistent format.
    try:
        if ext == ".wav":
            with open(raw_path, "rb") as src, open(sample_path, "wb") as dst:
                dst.write(src.read())
        else:
            from ..services.ffmpeg_audio import convert_audio_to_wav, get_ffmpeg_executable

            ffmpeg_used = get_ffmpeg_executable()
            log_event(
                "voice.upload.ffmpeg",
                f"Decoding with ffmpeg: {ffmpeg_used}",
            )
            convert_audio_to_wav(raw_path, sample_path)
        log_event("voice.upload.converted", f"Normalized voice sample to {sample_path}")

        from ..services.reference_audio import build_reference_wav_list

        reference_wavs = build_reference_wav_list(voice_dir, sample_path)
    except Exception as e:
        log_event("voice.upload.failed", f"Failed to convert voice sample: {e}", level="error")
        hint = str(e).strip()
        if len(hint) > 400:
            hint = hint[:400] + "…"
        raise HTTPException(
            status_code=400,
            detail=(
                "Failed to decode or convert this audio file. "
                "The backend uses ffmpeg from the `imageio-ffmpeg` package (no system PATH required). "
                f"If this persists: {hint}"
            ),
        )

    metadata = {
        "name": name,
        "engine": engine,
        "created_at": datetime.utcnow().isoformat(),
        "reference_wavs": reference_wavs,
    }
    with open(voice_dir / "metadata.json", "w") as f:
        json.dump(metadata, f, indent=2)

    profile = VoiceProfile(
        name=name,
        engine=engine,
        sample_path=str(sample_path),
        created_at=datetime.utcnow(),
    )
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    log_event("voice.upload.done", f"Voice profile '{name}' created successfully")

    return VoiceProfileResponse(
        id=profile.id,
        name=profile.name,
        engine=profile.engine,
        sample_path=profile.sample_path,
        created_at=profile.created_at,
    )


@router.get("/", response_model=list[VoiceProfileResponse])
async def list_voices(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(VoiceProfile).order_by(VoiceProfile.name))
    profiles = result.scalars().all()
    return [
        VoiceProfileResponse(
            id=p.id, name=p.name, engine=p.engine,
            sample_path=p.sample_path, created_at=p.created_at,
        )
        for p in profiles
    ]


@router.get("/{voice_id}", response_model=VoiceProfileResponse)
async def get_voice(voice_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(VoiceProfile).where(VoiceProfile.id == voice_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Voice profile not found")
    return VoiceProfileResponse(
        id=profile.id, name=profile.name, engine=profile.engine,
        sample_path=profile.sample_path, created_at=profile.created_at,
    )


@router.delete("/{voice_id}")
async def delete_voice(voice_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(VoiceProfile).where(VoiceProfile.id == voice_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Voice profile not found")

    voice_dir = VOICES_DIR / profile.name
    if voice_dir.exists():
        import shutil
        shutil.rmtree(voice_dir)

    await db.delete(profile)
    await db.commit()
    return {"status": "deleted"}


@router.post("/{voice_id}/preview")
async def preview_voice(
    voice_id: int,
    text: str = Form(DEFAULT_VOICE_PREVIEW_TEXT),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(VoiceProfile).where(VoiceProfile.id == voice_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Voice profile not found")

    from ..config import OUTPUTS_DIR
    preview_path = str(OUTPUTS_DIR / f"preview_{profile.name}.wav")

    try:
        log_event("voice.preview.start", f"Generating voice preview for '{profile.name}' with {profile.engine}")
        if profile.engine == "xtts":
            from ..services.tts_xtts import synthesize
            synthesize(text, profile.sample_path, preview_path)
        else:
            from ..services.tts_styletts import synthesize
            try:
                synthesize(text, profile.sample_path, preview_path)
            except Exception as style_err:
                log_event(
                    "voice.preview.fallback",
                    f"StyleTTS2 failed for '{profile.name}', falling back to XTTS: {style_err}",
                    level="warning",
                )
                from ..services.tts_xtts import synthesize as synthesize_xtts
                synthesize_xtts(text, profile.sample_path, preview_path)
        log_event("voice.preview.done", f"Voice preview generated for '{profile.name}'")
    except Exception as e:
        log_event("voice.preview.failed", f"Preview failed for '{profile.name}': {e}", level="error")
        raise HTTPException(status_code=500, detail=f"TTS failed: {str(e)}")

    filename = os.path.basename(preview_path)
    return {"audio_url": f"/audio/{filename}"}
