from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .services.win_ffmpeg_dlls import prepare_windows_ffmpeg_dlls

prepare_windows_ffmpeg_dlls()

from .database import init_db
from .config import OUTPUTS_DIR, VOICES_DIR
from .routers import chats, topics, voices, generate, models


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(title="The Debater", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/audio", StaticFiles(directory=str(OUTPUTS_DIR)), name="audio")
app.mount("/voice-samples", StaticFiles(directory=str(VOICES_DIR)), name="voice-samples")

app.include_router(chats.router, prefix="/api/chats", tags=["chats"])
app.include_router(topics.router, prefix="/api/topics", tags=["topics"])
app.include_router(voices.router, prefix="/api/voices", tags=["voices"])
app.include_router(generate.router, prefix="/api/generate", tags=["generate"])
app.include_router(models.router, prefix="/api/models", tags=["models"])


@app.get("/api/health")
async def health():
    return {"status": "ok"}
