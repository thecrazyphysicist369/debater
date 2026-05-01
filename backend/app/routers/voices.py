import os
import json
from datetime import datetime
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..database import get_db
from ..models import VoiceProfile
from ..config import VOICES_DIR
from ..schemas import VoiceProfileResponse

router = APIRouter()


@router.post("/", response_model=VoiceProfileResponse)
async def create_voice(
    name: str = Form(...),
    engine: str = Form("xtts"),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    if engine not in ("xtts", "styletts2"):
        raise HTTPException(status_code=400, detail="Engine must be 'xtts' or 'styletts2'")

    existing = await db.execute(select(VoiceProfile).where(VoiceProfile.name == name))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail=f"Voice profile '{name}' already exists")

    voice_dir = VOICES_DIR / name
    voice_dir.mkdir(parents=True, exist_ok=True)

    ext = os.path.splitext(file.filename)[1] or ".wav"
    sample_path = voice_dir / f"sample{ext}"

    content = await file.read()
    with open(sample_path, "wb") as f:
        f.write(content)

    metadata = {"name": name, "engine": engine, "created_at": datetime.utcnow().isoformat()}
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
async def preview_voice(voice_id: int, text: str = Form("Hello, this is a voice preview."), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(VoiceProfile).where(VoiceProfile.id == voice_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Voice profile not found")

    from ..config import OUTPUTS_DIR
    preview_path = str(OUTPUTS_DIR / f"preview_{profile.name}.wav")

    try:
        if profile.engine == "xtts":
            from ..services.tts_xtts import synthesize
            synthesize(text, profile.sample_path, preview_path)
        else:
            from ..services.tts_styletts import synthesize
            synthesize(text, profile.sample_path, preview_path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTS failed: {str(e)}")

    filename = os.path.basename(preview_path)
    return {"audio_url": f"/audio/{filename}"}
