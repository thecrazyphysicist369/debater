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

# Default text for Voice Lab preview (same string used by the frontend).
DEFAULT_VOICE_PREVIEW_TEXT = """English:
"The problem isn't the policy itself — it's the complete absence of accountability. You can design the most brilliant scheme on paper, but if there's no mechanism to measure outcomes, no one to answer when it fails, then what exactly are we celebrating? Three years in, and we still don't have a single credible report on ground impact. That's not governance — that's theatre."

Hindi:
"देखिए, मैं यह नहीं कह रहा कि इरादा गलत था — इरादा शायद सही था। लेकिन नीयत और नतीजे में फ़र्क होता है। जब किसान अभी भी कर्ज़ में डूबा है, जब बेरोज़गारी के आंकड़े छुपाए जा रहे हैं, तो यह भाषण किसके काम का है? ज़मीनी हक़ीक़त यह है कि आम आदमी आज भी वहीं खड़ा है जहाँ दस साल पहले था।"

Hinglish:
"Yaar, main samajh sakta hoon ki intentions theek the — but bhai, intentions se kya hota hai? At the end of the day, results matter. Aur results kya hain? Unemployment up, inflation up, aur rupee ka haal toh mat poochho. Phir bhi log bolte hain 'give it more time' — kitna time yaar? Hum log tab tak wait karein jab tak next election aa jaaye? That's not an argument, that's just deflection."
"""

XTTS_MODEL_NAME = "tts_models/multilingual/multi-dataset/xtts_v2"

STYLETTS2_MODEL_DIR = MODELS_DIR / "styletts2"
STYLETTS2_MODEL_DIR.mkdir(parents=True, exist_ok=True)
