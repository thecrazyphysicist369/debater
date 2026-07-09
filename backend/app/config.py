import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
VOICES_DIR = DATA_DIR / "voices"
OUTPUTS_DIR = DATA_DIR / "outputs"
MODELS_DIR = DATA_DIR / "models"
VOICEBOX_DATA_DIR = DATA_DIR / "voicebox"
DB_PATH = DATA_DIR / "debater.db"

# Built React app (npm run build). When present, FastAPI serves the UI itself,
# so no separate Vite dev server / extra console window is needed.
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"

VOICES_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
MODELS_DIR.mkdir(parents=True, exist_ok=True)
VOICEBOX_DATA_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_URL = f"sqlite+aiosqlite:///{DB_PATH}"
# Where the backend reaches Ollama (not the browser). Override if Ollama runs elsewhere (Docker, WSL, etc.).
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")

# Voice Lab preview scripts (one language each — used when creating/regenerating preview.wav).
VOICE_PREVIEW_TEXT_EN = (
    "The problem isn't the policy itself — it's the complete absence of accountability. "
    "You can design the most brilliant scheme on paper, but if there's no mechanism to measure outcomes, "
    "no one to answer when it fails, then what exactly are we celebrating? Three years in, and we still "
    "don't have a single credible report on ground impact. That's not governance — that's theatre."
)

VOICE_PREVIEW_TEXT_HI = (
    "देखिए, मैं यह नहीं कह रहा कि इरादा गलत था — इरादा शायद सही था। लेकिन नीयत और नतीजे में फ़र्क होता है। "
    "जब किसान अभी भी कर्ज़ में डूबा है, जब बेरोज़गारी के आंकड़े छुपाए जा रहे हैं, तो यह भाषण किसके काम का है? "
    "ज़मीनी हक़ीक़त यह है कि आम आदमी आज भी वहीं खड़ा है जहाँ दस साल पहले था।"
)


def normalize_preview_language(lang: str | None) -> str:
    """Map user input to 'en' or 'hi' for preview script selection."""
    raw = (lang or "en").strip().lower()
    if raw in ("hi", "hin", "hindi", "हिंदी"):
        return "hi"
    return "en"


def preview_text_for_language(lang: str | None) -> str:
    if normalize_preview_language(lang) == "hi":
        return VOICE_PREVIEW_TEXT_HI
    return VOICE_PREVIEW_TEXT_EN


def xtts_language_for_preview(lang: str | None) -> str:
    return "hi" if normalize_preview_language(lang) == "hi" else "en"

XTTS_MODEL_NAME = "tts_models/multilingual/multi-dataset/xtts_v2"

STYLETTS2_MODEL_DIR = MODELS_DIR / "styletts2"
STYLETTS2_MODEL_DIR.mkdir(parents=True, exist_ok=True)
