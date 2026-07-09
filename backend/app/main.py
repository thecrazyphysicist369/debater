from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .services.win_ffmpeg_dlls import prepare_windows_ffmpeg_dlls

prepare_windows_ffmpeg_dlls()

from .database import init_db
from .config import OUTPUTS_DIR, VOICES_DIR, FRONTEND_DIST
from .routers import chats, topics, voices, generate, models, training
from .services.voicebox_runtime import ensure_initialized as init_voicebox


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    init_voicebox()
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
app.include_router(training.router, prefix="/api/training", tags=["training"])


@app.get("/api/health")
async def health():
    return {"status": "ok"}


# Serve the built React app from FastAPI (single process, single port).
# Run `npm run build` in frontend/ to produce frontend/dist. During UI
# development you can still use `npm run dev` (Vite) on port 3000.
if FRONTEND_DIST.exists():
    _INDEX_HTML = FRONTEND_DIST / "index.html"

    @app.get("/")
    async def _spa_index():
        return FileResponse(_INDEX_HTML)

    @app.get("/{full_path:path}")
    async def _spa_fallback(full_path: str):
        # Let the API/static mounts own their prefixes; anything unknown there is a real 404.
        if full_path.startswith(("api/", "audio/", "voice-samples/")):
            raise HTTPException(status_code=404)
        target = (FRONTEND_DIST / full_path).resolve()
        if FRONTEND_DIST in target.parents and target.is_file():
            return FileResponse(target)
        # Unknown path -> let React Router handle it client-side.
        return FileResponse(_INDEX_HTML)
