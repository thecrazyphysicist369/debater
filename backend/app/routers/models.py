import asyncio
from fastapi import APIRouter, HTTPException
from ..services import ollama
from ..services import tts_xtts, tts_styletts
from ..schemas import ModelListResponse, OllamaModel

router = APIRouter()


@router.get("/", response_model=ModelListResponse)
async def list_models():
    raw_models = await ollama.list_models()

    tts_engines = []
    if tts_xtts.is_available():
        tts_engines.append("xtts")
    if tts_styletts.is_available():
        tts_engines.append("styletts2")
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
    }


@router.post("/tts/load/{engine}")
async def load_tts_model(engine: str):
    if engine == "xtts":
        if not tts_xtts.is_available():
            raise HTTPException(status_code=400, detail="TTS package not installed. Run: pip install TTS")
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, tts_xtts.preload)
        return tts_xtts.get_status()
    elif engine == "styletts2":
        if not tts_styletts.is_available():
            raise HTTPException(status_code=400, detail="styletts2 package not installed. Run: pip install styletts2")
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, tts_styletts.preload)
        return tts_styletts.get_status()
    else:
        raise HTTPException(status_code=400, detail=f"Unknown engine: {engine}. Use 'xtts' or 'styletts2'")
