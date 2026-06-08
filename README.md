# The Debater

**Transform WhatsApp group debates into voiced audio experiences — powered by local AI.**

The Debater takes your exported WhatsApp group chats, intelligently segments them by date and topic, cleans up the text, and generates natural multi-speaker audio where each participant has their own cloned voice. Everything runs locally on your machine — your conversations never leave your computer.

---

## What It Does

1. **Upload & Parse** — Drop in a WhatsApp chat export (`.txt`). The app parses every message, groups them by date, and shows you a clean dashboard with message counts and top contributors per day.

2. **Detect Topics** — Select one or more dates and hit "Detect Topics." A local LLM (via Ollama) reads through the conversation and identifies distinct debate topics, the speakers involved, and a brief summary of each.

3. **Clone Voices** — In the Voice Lab, upload a 10–20 second audio clip of each speaker. The app clones their voice using XTTS v2 or StyleTTS2, so the generated debate audio actually sounds like the real people. You can optionally **optimize or fine-tune** each clone against the speaker's real audio, with a live loss curve and a Stop button (see [Voice Optimization & Fine-tuning](#voice-optimization--fine-tuning)).

4. **Generate Debate Audio** — Pick your dates, topics, LLM, and TTS engine. The app cleans up typos and slang via the LLM, builds a natural script with an introduction narration ("The following debate is between X and Y. The topic is Z."), then synthesizes each speaker's lines with their cloned voice and stitches it all together into a single audio file.

---

## Beyond Debates — Other Use Cases

The Debater's architecture is general-purpose. Here are some ways it can be repurposed:

| Use Case | How |
|---|---|
| **Podcast from group chats** | Upload any group chat, pick interesting days, generate an audio episode |
| **Meeting minutes narrator** | Export a work group chat, detect agenda topics, generate a voiced summary |
| **Audiobook from conversations** | Turn long text conversations into listenable content with distinct character voices |
| **Language learning** | Feed chats in a foreign language, generate audio to practice listening comprehension |
| **Accessibility** | Convert text-heavy group discussions into audio for visually impaired users |
| **Content creation** | Turn real conversations into audio sketches or commentary with cloned voices |

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   React Frontend (Vite)                 │
│  ┌──────────┐  ┌───────────┐  ┌──────────────────────┐ │
│  │Dashboard │  │ Voice Lab │  │      Generate        │ │
│  │          │  │           │  │                      │ │
│  │ Upload   │  │ Clone     │  │ Select → Detect →    │ │
│  │ Browse   │  │ Preview   │  │ Configure → Play     │ │
│  │ Detect   │  │ Manage    │  │                      │ │
│  └──────────┘  └───────────┘  └──────────────────────┘ │
└──────────────────────┬──────────────────────────────────┘
                       │ HTTP / REST
┌──────────────────────▼──────────────────────────────────┐
│                 FastAPI Backend (Python)                 │
│  ┌────────┐ ┌────────┐ ┌────────┐ ┌─────────────────┐  │
│  │ Parser │ │ Ollama │ │  TTS   │ │ Audio Stitcher  │  │
│  │        │ │ Client │ │ Engine │ │                 │  │
│  └───┬────┘ └───┬────┘ └───┬────┘ └────────┬────────┘  │
│      │          │          │               │            │
│      ▼          ▼          ▼               ▼            │
│  ┌────────┐ ┌────────┐ ┌──────────────────────────┐    │
│  │ SQLite │ │ Ollama │ │   XTTS v2 / StyleTTS2    │    │
│  │   DB   │ │ :11434 │ │       (Local GPU)        │    │
│  └────────┘ └────────┘ └──────────────────────────┘    │
└─────────────────────────────────────────────────────────┘
```

---

## Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.10+ | 3.11 recommended |
| Node.js | 18+ | For the React frontend |
| Ollama | Latest | Must be installed and running with at least one model pulled |
| NVIDIA GPU | 8GB+ VRAM | Required for TTS models (CUDA) |
| CUDA Toolkit | 11.8+ | Must match your PyTorch installation |

### GPU VRAM Guidelines

| VRAM | What You Can Run |
|---|---|
| 8 GB | 7B LLM (quantized) + XTTS v2 — not simultaneously |
| 12–16 GB | 7B LLM + XTTS v2 comfortably |
| 24 GB | 13B+ LLM + XTTS v2 + StyleTTS2 concurrently |

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/thecrazyphysicist369/debater.git
cd debater
```

### 2. Set up the backend

```bash
cd backend
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux/macOS
source .venv/bin/activate

# Install PyTorch with CUDA first. Use cu128 for NVIDIA RTX 40/50 series (Blackwell sm_120).
# Older GPUs may use cu121. After changing PyTorch, reinstall: pip install -r requirements.txt
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu128

# Windows shortcuts from repo root:
#   scripts\install_torch_cu128.bat        — stable cu128 wheels
#   scripts\install_torch_nightly_cu128.bat — if logs still say "no kernel image" (newer GPU arch)

# Then install the rest
pip install -r requirements.txt
```

**If runtime logs show `torch.cuda.incompatible` or `no kernel image is available`:** your installed PyTorch was built without CUDA kernels for your GPU (typical with **cu121** wheels on **RTX 50-series**). Run `scripts\install_torch_cu128.bat`, restart the backend, and confirm with:

`python -c "import torch; x=torch.ones(1,device='cuda'); print(float(x*2))"` (should print `2.0`).

**After upgrading to PyTorch 2.9+,** Coqui may require `torchcodec`: run `pip install "coqui-tts[codec]"` in `backend\.venv` (already reflected in `requirements.txt` as `coqui-tts[codec]`).

**Windows + TorchCodec (`Could not load libtorchcodec` / FFmpeg):** TorchCodec’s DLLs need a **shared** FFmpeg build (DLLs like `avcodec-*.dll`), not only `ffmpeg.exe`. Install FFmpeg **Shared** and restart your terminal so `PATH` updates:

```bash
scripts\setup_ffmpeg_shared.bat
```

Or: `winget install -e --id Gyan.FFmpeg.Shared`. Optionally set `DEBATER_FFMPEG_BIN` to the folder that contains those DLLs (usually `...\bin`). Match PyTorch CUDA when reinstalling TorchCodec: `pip install --upgrade torchcodec --index-url https://download.pytorch.org/whl/cu128`.

### 3. Set up the frontend

```bash
cd frontend
npm install
```

### 4. Ensure Ollama is running

```bash
# Pull a model if you haven't already
ollama pull llama3.1

# Ollama should be running on http://localhost:11434
ollama serve
```

### 5. Start the app

**Windows (recommended):**
```bash
start.bat
```

This runs everything in **one console window**: it builds the React UI, starts Ollama in the background (no extra window), and launches the FastAPI backend, which also serves the UI. Your browser opens to **http://localhost:8000** automatically.

| Command | What it does |
|---|---|
| `start.bat` | Build (if needed) and run. The window *is* the app — press `Ctrl+C` to stop. |
| `start.bat --build` | Force a fresh UI build first (use after changing frontend code). |
| `restart.bat` | Stop the running server and start again. Accepts `--build` too. |
| `stop.bat` | Stop the server on port 8000 (use `stop.bat --ollama` to also stop Ollama). |

**Manual start (production-style, single process):**
```bash
# Build the UI once (re-run after frontend changes)
cd frontend
npm run build

# Run the backend — it serves both the API and the built UI
cd ../backend
.venv\Scripts\activate
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Then open **http://localhost:8000** in your browser.

**Frontend development (optional, with hot-reload):** If you're actively editing UI code and want live reload, run Vite separately. It proxies API calls to the backend on port 8000:
```bash
# Terminal 1 — Backend
cd backend
.venv\Scripts\activate
uvicorn app.main:app --host 0.0.0.0 --port 8000

# Terminal 2 — Frontend dev server
cd frontend
npm run dev
```
Then open **http://localhost:3000** (Vite dev server).

---

## Local data (not in Git)

These paths are listed in `.gitignore` so uploads, voice clones, models, and your database stay on your machine and are never pushed:

| Path | What it is |
|------|------------|
| `chats/` | Optional folder for WhatsApp export `.txt` copies you keep next to the repo |
| `voice_samples/` | Optional folder for raw recording clips (e.g. before uploading in Voice Lab) |
| `voice-models/` | Large downloaded TTS checkpoints if you use `setup_models.bat` or Hugging Face caches under this tree |
| `data/voices/` | Voice Lab profiles (normalized WAV + metadata per speaker) |
| `data/outputs/` | Generated debate audio files |
| `data/debater.db` | Local SQLite database (chats, messages, topics metadata) |

After a fresh `git clone`, run the app once; these directories are created as needed. To **pre-download** voice models into `voice-models/` without loading them in VRAM, run **`setup_models.bat`** from the project root (Windows).

---

## Installing Voice Models

Both TTS models are downloaded automatically the first time you use them, but you can also pre-load them from the Generate page by clicking "Load Model" next to each engine.

### XTTS v2 (Coqui)

Installed via the `TTS` Python package (already in `requirements.txt`). The model weights (~1.8 GB) are downloaded automatically on first use to your local cache (`~/.local/share/tts/`). To pre-download manually:

```bash
cd backend
.venv\Scripts\activate
python -c "from TTS.api import TTS; TTS('tts_models/multilingual/multi-dataset/xtts_v2')"
```

### StyleTTS2

Installed via the `styletts2` Python package (already in `requirements.txt`). The default **LibriTTS** checkpoint and helper weights (ASR, F0, PLBERT) are cached under `%USERPROFILE%\.cache\cached_path\` on first use. To pre-download without loading the full model into VRAM:

```bash
cd backend
.venv\Scripts\activate
python scripts\prefetch_styletts2.py
```

(The pip package uses the LibriTTS pretrained weights from [yl4579/StyleTTS2-LibriTTS](https://huggingface.co/yl4579/StyleTTS2-LibriTTS), not the single-speaker LJSpeech training checkpoint.)

### Loading Models in the App

Go to the **Generate** tab. In Step 3 ("Configure & Generate"), you'll see the status of each TTS engine. Click **Load Model** to download and initialize the engine. A green checkmark indicates the model is loaded and ready.

---

## How to Export a WhatsApp Chat

1. Open the WhatsApp group chat
2. Tap the three dots (⋮) → **More** → **Export chat**
3. Choose **Without media**
4. Save the `.txt` file
5. Upload it in The Debater's Dashboard

---

## Technical Details

### Chat Parser

The parser supports both common WhatsApp export formats:

- **12-hour:** `[1/15/26, 3:45 PM] John: message text`
- **24-hour:** `15/01/2026, 15:45 - John: message text`

It automatically filters out system messages (joins, leaves, media omitted, encryption notices) and handles multi-line messages. Messages are stored in SQLite, indexed by date for fast retrieval.

### Topic Detection

When you select dates and click "Detect Topics," the selected messages are sent to your chosen Ollama model with a system prompt that instructs it to identify distinct debate topics. The LLM returns structured JSON with topic titles, summaries, involved speakers, and estimated message counts. Chat text is truncated at 12,000 characters to stay within context windows.

### Script Cleaning

Before TTS synthesis, the raw chat messages are sent through the LLM again with a script-editing prompt. This pass fixes typos, expands abbreviations (brb → be right back, imo → in my opinion), removes emojis and links, and reformats the text for natural speech — while preserving the original meaning and tone.

### Voice Cloning (XTTS v2)

XTTS v2 from Coqui TTS uses a short reference audio clip (10–20 seconds) to extract speaker embeddings. These embeddings capture vocal characteristics — pitch, timbre, speaking pace — and apply them to synthesized speech. The model supports multilingual output and runs on CUDA GPUs.

### Voice Cloning (StyleTTS2)

StyleTTS2 uses a diffusion-based approach with style transfer. It takes a reference audio clip and transfers the speaking style to generated text. It tends to produce more expressive output but may require more VRAM. Both engines are interchangeable — you can pick which engine to use per voice profile.

---

## Voice Optimization & Fine-tuning

Default zero-shot cloning is sometimes off on accent, pitch, prosody, or general "throw" of the speech. The Voice Lab can iteratively improve a clone against the speaker's *real* audio. In the **Add Voice** form, pick a mode before clicking the create button:

| Mode | What it does | Cost |
|---|---|---|
| **Quick create** | One-shot clone (original behavior) | Instant |
| **Optimize** | Black-box search over the engine's knobs, scored against your real voice | Minutes (GPU or CPU) |
| **Fine-tune** | Real XTTS GPT fine-tune on the uploaded clip | GPU-only, slow |

While a run is active, a live panel shows a **loss curve** (current vs best), the current/best parameters, and a **Stop & keep best** button that ends the run and applies the best result so far. The winning parameters are written into the profile and `preview.wav` is regenerated automatically.

### Optimize (recommended)

Important: XTTS v2 and StyleTTS2 are *zero-shot* cloning models — there are no per-speaker weights to train in normal use, and the knobs (temperature, top_p, repetition_penalty, speed, `gpt_cond_len`, StyleTTS2 `alpha`/`beta`/`diffusion_steps`/`embedding_scale`, etc.) are non-differentiable inference settings. Optimize therefore treats them as a **search space** and uses a black-box optimizer:

1. A slice of your clip is held out as the comparison **target** (so the score isn't trivially perfect).
2. Each iteration synthesizes the eval text, scores it against the target with a composite loss, and the optimizer proposes the next parameters.
3. The best-scoring parameters are kept.

**Optimizers (search strategies):** TPE (Bayesian), CMA-ES, Random, Grid — powered by [Optuna](https://optuna.org/).

**Composite loss (weighted, each term toggleable):**

| Term | Measures | How |
|---|---|---|
| Speaker similarity | Identity / timbre / accent | Cosine distance on XTTS's own speaker embedding (no extra download) |
| Pitch / F0 | Intonation | `torchcrepe` F0 statistics |
| MCD | Spectral envelope | Mel-cepstral distortion with DTW alignment (librosa) |
| Prosody | Rate / energy | Voiced-ratio and RMS distance (librosa) |
| Intelligibility | Garbled output guard | Whisper ASR (via `transformers`) + WER (`jiwer`) |

**Tunable per run:** engine, strategy, iterations, early-stop patience, samples-per-trial (averages out XTTS randomness), seed, held-out fraction, eval text (defaults to a Hindi+English code-switch sentence), and the loss-term weights/toggles.

### Fine-tune (experimental, XTTS only)

Fine-tune performs a real Coqui XTTS GPT fine-tune: Whisper auto-transcribes your clip into an (audio, text) dataset, then trains for the configured epochs (with learning rate, batch size, grad-accum). Loss streams live; Stop saves the latest checkpoint. The fine-tuned checkpoint is stored under the profile and used for its preview. This needs a CUDA GPU and real time, and a single short clip yields limited, sometimes unstable gains — Optimize is usually the better first step.

> Concurrency: only one optimization/fine-tune job runs at a time (the TTS models hold the GPU). Starting a second returns HTTP 409.

> Note on Hindi+English: code-switching within one sentence is a base-model limitation. Optimization improves pitch/prosody/timbre and picks the best reference/language, but the deeper fix is per-segment language routing (planned).

### Audio Pipeline

1. An intro narration is generated: *"The following debate is between X and Y. The topic is Z."*
2. Each speaker turn is synthesized individually using the assigned voice profile
3. Segments are stitched with 0.5-second pauses between turns
4. The final output is a single WAV file served via the `/audio/` endpoint

### API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/api/chats/upload` | POST | Upload and parse a WhatsApp .txt export |
| `/api/chats/` | GET | List all uploaded chats |
| `/api/chats/{id}/dates` | GET | Get date summaries for a chat |
| `/api/chats/{id}/messages` | GET | Get messages, optionally filtered by date |
| `/api/topics/detect` | POST | Detect debate topics in selected dates |
| `/api/voices/` | GET/POST | List or create voice profiles |
| `/api/voices/{id}/preview` | POST | Preview a cloned voice with sample text |
| `/api/training/optimize` | POST | Start a hyperparameter-optimization run for a voice |
| `/api/training/finetune` | POST | Start an XTTS fine-tune run for a voice |
| `/api/training/{job_id}/status` | GET | Poll a run's loss history and best parameters |
| `/api/training/{job_id}/stop` | POST | Stop a run and keep the best result |
| `/api/training/active` | GET | Get the currently running job, if any |
| `/api/generate/` | POST | Generate full debate audio |
| `/api/generate/history` | GET | List previous generations |
| `/api/models/` | GET | List available Ollama models and TTS engines |

---

## Project Structure

```
the_debater/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app: API, static files, and the built React UI
│   │   ├── config.py            # Paths, database URL, Ollama URL
│   │   ├── database.py          # Async SQLAlchemy engine and session
│   │   ├── models.py            # ORM models (Chat, Message, VoiceProfile, etc.)
│   │   ├── schemas.py           # Pydantic request/response models
│   │   ├── parser.py            # WhatsApp chat parser (dual format)
│   │   ├── routers/
│   │   │   ├── chats.py         # Chat upload and browsing endpoints
│   │   │   ├── topics.py        # Topic detection endpoint
│   │   │   ├── voices.py        # Voice profile CRUD
│   │   │   ├── generate.py      # Audio generation pipeline
│   │   │   ├── training.py      # Voice optimize / fine-tune jobs
│   │   │   └── models.py        # Available models listing
│   │   └── services/
│   │       ├── ollama.py        # Ollama HTTP client
│   │       ├── tts_xtts.py      # XTTS v2 synthesis + fine-tuned inference
│   │       ├── tts_styletts.py  # StyleTTS2 synthesis wrapper
│   │       ├── audio.py         # Audio stitching and script parsing
│   │       └── voice_optimize/  # Training engine: job manager, losses,
│   │           #                  target prep, Optuna search, XTTS fine-tune
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.jsx              # Route definitions
│   │   ├── main.jsx             # Entry point
│   │   ├── api/client.js        # API client (Axios)
│   │   ├── components/          # Reusable UI components (incl. TrainingPanel)
│   │   └── pages/               # Dashboard, Voice Lab, Generate
│   ├── dist/                    # Built UI (served by FastAPI; created by npm run build)
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── data/
│   ├── voices/                  # Voice samples and metadata
│   └── outputs/                 # Generated audio files
├── README.md
├── start.bat                    # Build + run everything in one window
├── restart.bat                  # Stop and start again
└── stop.bat                     # Stop the server
```

---

## Configuration

Edit `backend/app/config.py` to change:

- **`OLLAMA_BASE_URL`** — Default: `http://localhost:11434`. Change if Ollama runs on a different port.
- **`DATA_DIR`** — Where voice samples and generated audio are stored.
- **`DATABASE_URL`** — SQLite database location.

---

## License

MIT
