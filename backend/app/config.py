from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
VOICES_DIR = DATA_DIR / "voices"
OUTPUTS_DIR = DATA_DIR / "outputs"
MODELS_DIR = DATA_DIR / "models"
DB_PATH = DATA_DIR / "debater.db"

VOICES_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
MODELS_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_URL = f"sqlite+aiosqlite:///{DB_PATH}"
OLLAMA_BASE_URL = "http://localhost:11434"

XTTS_MODEL_NAME = "tts_models/multilingual/multi-dataset/xtts_v2"

STYLETTS2_MODEL_DIR = MODELS_DIR / "styletts2"
STYLETTS2_MODEL_DIR.mkdir(parents=True, exist_ok=True)
