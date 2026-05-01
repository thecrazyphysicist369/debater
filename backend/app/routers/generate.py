import os
import uuid
import tempfile
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..database import get_db
from ..models import Message, VoiceProfile, GeneratedAudio
from ..config import OUTPUTS_DIR
from ..schemas import GenerateRequest, GenerateResponse
from ..services import ollama
from ..services.audio import parse_script_to_segments, stitch_audio_files, build_intro_narration

router = APIRouter()


@router.post("/", response_model=GenerateResponse)
async def generate_audio(req: GenerateRequest, db: AsyncSession = Depends(get_db)):
    query = (
        select(Message)
        .where(Message.chat_id == req.chat_id)
        .where(Message.date_key.in_(req.dates))
        .order_by(Message.timestamp)
    )
    result = await db.execute(query)
    messages = result.scalars().all()

    if not messages:
        raise HTTPException(status_code=404, detail="No messages found")

    chat_text = "\n".join(f"{m.speaker}: {m.content}" for m in messages)

    cleaned_script = await ollama.clean_script(req.llm_model, chat_text)

    segments = parse_script_to_segments(cleaned_script)
    if not segments:
        raise HTTPException(status_code=400, detail="Could not parse cleaned script into segments")

    speakers = list(set(s["speaker"] for s in segments))

    voice_result = await db.execute(select(VoiceProfile))
    voice_profiles = {vp.name: vp for vp in voice_result.scalars().all()}

    voice_map = {}
    tts_engine_map = {}
    for speaker in speakers:
        if speaker in voice_profiles:
            vp = voice_profiles[speaker]
            voice_map[speaker] = vp.sample_path
            tts_engine_map[speaker] = vp.engine
        else:
            for name, vp in voice_profiles.items():
                if name.lower() in speaker.lower() or speaker.lower() in name.lower():
                    voice_map[speaker] = vp.sample_path
                    tts_engine_map[speaker] = vp.engine
                    break

    intro_text = build_intro_narration(speakers, req.topics)
    intro_segment = {"speaker": "_narrator", "text": intro_text}

    first_voice = next(iter(voice_map.values()), None)
    if first_voice:
        voice_map["_narrator"] = first_voice

    all_segments = [intro_segment] + segments

    job_id = uuid.uuid4().hex[:12]
    tmp_dir = os.path.join(tempfile.gettempdir(), f"debater_{job_id}")
    os.makedirs(tmp_dir, exist_ok=True)

    audio_paths = []
    for i, seg in enumerate(all_segments):
        speaker = seg["speaker"]
        text = seg["text"]
        out_path = os.path.join(tmp_dir, f"seg_{i:04d}.wav")

        sample = voice_map.get(speaker)
        engine = tts_engine_map.get(speaker, req.tts_engine)

        try:
            if engine == "styletts2":
                from ..services.tts_styletts import synthesize
            else:
                from ..services.tts_xtts import synthesize

            if sample:
                synthesize(text, sample, out_path)
            else:
                synthesize(text, "", out_path)
            audio_paths.append(out_path)
        except Exception as e:
            print(f"TTS error for segment {i}: {e}")
            continue

    if not audio_paths:
        raise HTTPException(status_code=500, detail="No audio segments generated")

    output_filename = f"debate_{job_id}.wav"
    output_path = str(OUTPUTS_DIR / output_filename)
    duration = stitch_audio_files(audio_paths, output_path)

    record = GeneratedAudio(
        chat_id=req.chat_id,
        title=f"Debate: {', '.join(req.topics[:3])}",
        dates=",".join(req.dates),
        topics=",".join(req.topics),
        file_path=output_path,
        created_at=datetime.utcnow(),
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    import shutil
    shutil.rmtree(tmp_dir, ignore_errors=True)

    return GenerateResponse(
        audio_id=record.id,
        audio_url=f"/audio/{output_filename}",
        title=record.title,
        duration_seconds=round(duration, 2),
    )


@router.get("/history")
async def generation_history(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(GeneratedAudio).order_by(GeneratedAudio.created_at.desc())
    )
    records = result.scalars().all()
    return [
        {
            "id": r.id,
            "title": r.title,
            "dates": r.dates,
            "topics": r.topics,
            "audio_url": f"/audio/{os.path.basename(r.file_path)}",
            "created_at": r.created_at.isoformat(),
        }
        for r in records
    ]
