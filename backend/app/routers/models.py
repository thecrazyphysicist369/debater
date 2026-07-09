import asyncio
import os
from pathlib import Path
from fastapi import APIRouter, HTTPException
from ..services import ollama
from ..services import tts_xtts, tts_styletts, tts_voicebox
from ..schemas import ModelListResponse, OllamaModel
from ..services.runtime_log import log_event, get_events, clear_events

router = APIRouter()


@router.get("/", response_model=ModelListResponse)
async def list_models():
    raw_models = await ollama.list_models()

    tts_engines = []
    if tts_xtts.is_available():
        tts_engines.append("xtts")
    if tts_styletts.is_available():
        tts_engines.append("styletts2")
    if tts_voicebox.is_available():
        tts_engines.append("voicebox")
    if not tts_engines:
        tts_engines = ["xtts", "styletts2"]

    return ModelListResponse(
        ollama_models=[
            OllamaModel(
                name=m["name"],
                size=m["size"],
                modified_at=m["modified_at"],
            )
            for m in raw_models
        ],
        tts_engines=tts_engines,
    )


@router.get("/tts/status")
async def tts_status():
    return {
        "xtts": tts_xtts.get_status(),
        "styletts2": tts_styletts.get_status(),
        "voicebox": tts_voicebox.get_status(),
    }


@router.post("/tts/load/{engine}")
async def load_tts_model(engine: str):
    if engine == "xtts":
        if not tts_xtts.is_available():
            raise HTTPException(status_code=400, detail="XTTS package not installed. Run: pip install coqui-tts")
        log_event("model.load.start", "Loading XTTS model into GPU/CPU memory")
        loop = asyncio.get_event_loop()
        try:
            await loop.run_in_executor(None, tts_xtts.preload)
            log_event("model.load.done", "XTTS model loaded successfully")
            return tts_xtts.get_status()
        except Exception as e:
            log_event("model.load.failed", f"XTTS load failed: {e}", level="error")
            raise
    elif engine == "styletts2":
        if not tts_styletts.is_available():
            raise HTTPException(status_code=400, detail="styletts2 package not installed. Run: pip install styletts2")
        log_event("model.load.start", "Loading StyleTTS2 model into GPU/CPU memory")
        loop = asyncio.get_event_loop()
        try:
            await loop.run_in_executor(None, tts_styletts.preload)
            log_event("model.load.done", "StyleTTS2 model loaded successfully")
            return tts_styletts.get_status()
        except Exception as e:
            log_event("model.load.failed", f"StyleTTS2 load failed: {e}", level="error")
            raise
    elif engine == "voicebox":
        if not tts_voicebox.is_available():
            raise HTTPException(
                status_code=400,
                detail="VoiceBox backend not available. Install VoiceBox dependencies (see README).",
            )
        sub_engine = "qwen"
        model_size = "1.7B"
        log_event("model.load.start", f"Loading VoiceBox sub-engine '{sub_engine}'")
        try:
            await tts_voicebox.preload(sub_engine, model_size)
            log_event("model.load.done", f"VoiceBox '{sub_engine}' loaded")
            return tts_voicebox.get_status()
        except Exception as e:
            log_event("model.load.failed", f"VoiceBox load failed: {e}", level="error")
            raise HTTPException(status_code=500, detail=str(e)) from e
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown engine: {engine}. Use 'xtts', 'styletts2', or 'voicebox'",
        )


@router.get("/runtime-logs")
async def runtime_logs(limit: int = 200):
    return {"events": get_events(limit=limit)}


@router.delete("/runtime-logs")
async def clear_runtime_logs():
    clear_events()
    return {"status": "cleared"}


@router.get("/tts/locations")
async def tts_locations():
    home = Path.home()
    return {
        "xtts": {
            "likely_cache_dirs": [
                str(home / ".local" / "share" / "tts"),
                str(home / "AppData" / "Local" / "tts"),
            ],
            "env": {
                "TTS_HOME": os.getenv("TTS_HOME"),
                "XDG_DATA_HOME": os.getenv("XDG_DATA_HOME"),
            },
        },
        "styletts2": {
            "cache_dir": str(home / ".cache" / "cached_path"),
            "env": {
                "HF_HOME": os.getenv("HF_HOME"),
            },
        },
    }
