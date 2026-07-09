import os
import uuid
import tempfile
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..database import get_db
from ..models import Message, VoiceProfile, GeneratedAudio
from ..config import OUTPUTS_DIR, VOICES_DIR
from ..schemas import GenerateRequest, GenerateResponse
from ..services import ollama
from ..services.audio import parse_script_to_segments, stitch_audio_files, build_intro_narration
from ..services.runtime_log import log_event
from ..services.voice_metadata import inference_kwargs_for_engine, load_metadata, merge_defaults

router = APIRouter()


def _synth_kwargs_for_profile(voice_dir: Path | None, engine: str) -> dict:
    if voice_dir and voice_dir.is_dir():
        meta = load_metadata(voice_dir)
        return inference_kwargs_for_engine(meta, engine)
    return merge_defaults(engine, "synthesis", None)


def _voice_dir_for_sample(sample: str | None) -> Path | None:
    if sample and Path(sample).is_file():
        return Path(sample).parent
    return None


def _norm_name(s: str) -> str:
    return (s or "").strip().lower()


def _pick_voice_profile(
    speaker: str,
    speaker_voice_map: dict[str, int] | None,
    profiles_by_id: dict[int, VoiceProfile],
    voice_profiles: dict[str, VoiceProfile],
) -> VoiceProfile | None:
    """Resolve LLM segment speaker to a VoiceProfile: explicit map first, then name fuzzy match."""
    sn = _norm_name(speaker)
    if speaker_voice_map and profiles_by_id:
        for chat_name, vid in speaker_voice_map.items():
            if _norm_name(chat_name) == sn:
                vp = profiles_by_id.get(vid)
                if vp:
                    return vp
        for chat_name, vid in speaker_voice_map.items():
            cn = _norm_name(chat_name)
            if cn and (cn in sn or sn in cn):
                vp = profiles_by_id.get(vid)
                if vp:
                    return vp
    if speaker in voice_profiles:
        return voice_profiles[speaker]
    for name, vp in voice_profiles.items():
        nl, sl = name.lower(), speaker.lower()
        if nl in sl or sl in nl:
            return vp
    return None


@router.post("/", response_model=GenerateResponse)
async def generate_audio(req: GenerateRequest, db: AsyncSession = Depends(get_db)):
    log_event("generate.start", f"Generation started for chat={req.chat_id}, dates={len(req.dates)}, topics={len(req.topics)}")
    query = (
        select(Message)
        .where(Message.chat_id == req.chat_id)
        .where(Message.date_key.in_(req.dates))
        .order_by(Message.timestamp)
    )
    result = await db.execute(query)
    messages = result.scalars().all()

    if not messages:
        log_event("generate.failed", "No messages found for selected dates", level="error")
        raise HTTPException(status_code=404, detail="No messages found")

    chat_text = "\n".join(f"{m.speaker}: {m.content}" for m in messages)

    log_event("generate.llm", f"Cleaning script with model '{req.llm_model}'")
    cleaned_script = await ollama.clean_script(req.llm_model, chat_text)

    segments = parse_script_to_segments(cleaned_script)
    if not segments:
        log_event("generate.failed", "Could not parse cleaned script into speaker segments", level="error")
        raise HTTPException(status_code=400, detail="Could not parse cleaned script into segments")
    log_event("generate.script.ready", f"Parsed {len(segments)} speaker segments from LLM output")

    speakers = list(set(s["speaker"] for s in segments))

    voice_result = await db.execute(select(VoiceProfile))
    all_profiles = list(voice_result.scalars().all())
    voice_profiles = {vp.name: vp for vp in all_profiles}

    profiles_by_id: dict[int, VoiceProfile] = {}
    if req.speaker_voice_map:
        wanted_ids = {vid for vid in req.speaker_voice_map.values() if vid}
        if wanted_ids:
            pr = await db.execute(select(VoiceProfile).where(VoiceProfile.id.in_(wanted_ids)))
            for vp in pr.scalars().all():
                profiles_by_id[vp.id] = vp

    voice_map = {}
    tts_engine_map = {}
    voice_meta_map: dict[str, dict] = {}
    for speaker in speakers:
        vp = _pick_voice_profile(speaker, req.speaker_voice_map, profiles_by_id, voice_profiles)
        if vp:
            voice_map[speaker] = vp.sample_path
            tts_engine_map[speaker] = vp.engine
            vd = VOICES_DIR / vp.name
            if vd.is_dir():
                voice_meta_map[speaker] = load_metadata(vd)

    intro_text = build_intro_narration(speakers, req.topics)
    intro_segment = {"speaker": "_narrator", "text": intro_text}

    first_voice = None
    if profiles_by_id:
        first_voice = next(iter(profiles_by_id.values())).sample_path
    if not first_voice:
        first_voice = next(iter(voice_map.values()), None)
    if first_voice:
        narrator_engine = req.tts_engine
        for vp in all_profiles:
            if vp.sample_path == first_voice:
                narrator_engine = vp.engine
                break
        voice_map["_narrator"] = first_voice
        tts_engine_map["_narrator"] = narrator_engine
        for vp in all_profiles:
            if vp.sample_path == first_voice:
                vd = VOICES_DIR / vp.name
                if vd.is_dir():
                    voice_meta_map["_narrator"] = load_metadata(vd)
                break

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
        vdir = _voice_dir_for_sample(sample)
        skw = _synth_kwargs_for_profile(vdir, engine)
        seg_meta = voice_meta_map.get(speaker, load_metadata(vdir) if vdir else {})

        try:
            if engine == "voicebox":
                from ..services.tts_voicebox import synthesize_async

                vb_id = seg_meta.get("voicebox_profile_id")
                if not vb_id:
                    log_event(
                        "generate.segment.skipped",
                        f"Segment {i}: VoiceBox profile id missing for {speaker}",
                        level="warning",
                    )
                    continue
                await synthesize_async(text, vb_id, out_path, meta=seg_meta, **skw)
            elif engine == "styletts2":
                from ..services.tts_styletts import synthesize as synth_style
                from ..services.tts_xtts import synthesize as synth_xtts

                if sample:
                    try:
                        synth_style(text, sample, out_path, **skw)
                    except Exception as style_err:
                        log_event(
                            "generate.segment.fallback",
                            f"Segment {i} StyleTTS2 failed; fallback to XTTS: {style_err}",
                            level="warning",
                        )
                        synth_xtts(text, sample, out_path, **skw)
                else:
                    sk_default = _synth_kwargs_for_profile(None, engine)
                    try:
                        synth_style(text, "", out_path, **sk_default)
                    except Exception as style_err:
                        log_event(
                            "generate.segment.fallback",
                            f"Segment {i} StyleTTS2 failed with default voice; fallback to XTTS: {style_err}",
                            level="warning",
                        )
                        synth_xtts(text, "", out_path, **sk_default)
            else:
                from ..services.tts_xtts import synthesize

                if sample:
                    synthesize(text, sample, out_path, **skw)
                else:
                    sk_default = _synth_kwargs_for_profile(None, engine)
                    synthesize(text, "", out_path, **sk_default)
            audio_paths.append(out_path)
        except Exception as e:
            log_event("generate.segment.failed", f"Segment {i} failed ({speaker}/{engine}): {e}", level="error")
            continue

    if not audio_paths:
        log_event("generate.failed", "No audio segments generated", level="error")
        raise HTTPException(status_code=500, detail="No audio segments generated")

    output_filename = f"debate_{job_id}.wav"
    output_path = str(OUTPUTS_DIR / output_filename)
    duration = stitch_audio_files(audio_paths, output_path)
    log_event("generate.stitch.done", f"Stitched {len(audio_paths)} segments into {output_filename}")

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
