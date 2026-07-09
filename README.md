# The Debater

**Transform WhatsApp group debates into voiced audio experiences — powered by local AI.**

The Debater takes your exported WhatsApp group chats, intelligently segments them by date and topic, cleans up the text, and generates natural multi-speaker audio where each participant has their own cloned voice. Everything runs locally on your machine — your conversations never leave your computer.

## Screenshots

### Dashboard

Upload a WhatsApp `.txt` export, browse chats by date, and follow runtime logs from the same screen.

![Dashboard — upload and browse WhatsApp chat exports](docs/screenshots/dashboard.png)

### Voice Lab

Create voice profiles with XTTS v2, StyleTTS2, or Voice Box — upload a sample, tune advanced parameters, and preview the clone.

![Voice Lab — new voice profile with engine and creation options](docs/screenshots/voice-lab.png)

---

## What It Does

1. **Upload & Parse** — Drop in a WhatsApp chat export (`.txt`). The app parses every message, groups them by date, and shows you a clean dashboard with message counts and top contributors per day.

2. **Detect Topics** — Select one or more dates and hit "Detect Topics." A local LLM (via Ollama) reads through the conversation and identifies distinct debate topics, the speakers involved, and a brief summary of each.

3. **Clone Voices** — In the **Voice Lab**, upload a 10–30+ second audio clip of each speaker. Choose a TTS engine per profile:
   - **XTTS v2** (Coqui) — multilingual zero-shot cloning
   - **StyleTTS2** — diffusion-based style transfer
   - **Voice Box** (embedded [VoiceBox](https://github.com/jamiepine/voicebox)) — multi-engine cloning (Qwen3-TTS, LuxTTS, Chatterbox, Chatterbox Turbo, TADA) with reference-text conditioning, optional Whisper auto-transcription, and post-processing effects

   For XTTS and StyleTTS2 you can optionally **optimize or fine-tune** each clone against the speaker's real audio, with a live loss curve and a Stop button (see [Voice Optimization & Fine-tuning](#voice-optimization--fine-tuning)). Voice Box profiles use quick create only.

4. **Generate Debate Audio** — Pick your dates, topics, and LLM. On the **Generate** tab, assign each chat speaker to a voice profile, then generate. The app cleans up typos and slang via the LLM, builds a natural script with an introduction narration ("The following debate is between X and Y. The topic is Z."), synthesizes each speaker's lines with **that profile's engine and settings**, and stitches everything into a single WAV file.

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
│  │ Browse   │  │ Preview   │  │ Assign speakers →    │ │
│  │ Detect   │  │ Manage    │  │ Configure → Play     │ │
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
│  │ SQLite │ │ Ollama │ │ XTTS v2 / StyleTTS2 /     │    │
│  │debater │ │ :11434 │ │ VoiceBox (embedded, GPU)  │    │
│  └────────┘ └────────┘ └──────────────────────────┘    │
└─────────────────────────────────────────────────────────┘
```

Voice Box runs **inside** the same FastAPI process — no separate VoiceBox desktop app or HTTP server on port 17493. Profiles are **mirrored**: Debater stores `data/voices/{name}/` plus metadata, and a linked profile lives in VoiceBox's SQLite under `data/voicebox/`.

---

## Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.10+ | 3.11 recommended for XTTS/StyleTTS2; **Voice Box deps target 3.12+** |
| Node.js | 18+ | For the React frontend |
| Git | Latest | Needed to vendor the VoiceBox source tree (see below) |
| Ollama | Latest | Must be installed and running with at least one model pulled |
| NVIDIA GPU | 8GB+ VRAM | Required for TTS models (CUDA) |
| CUDA Toolkit | 11.8+ | Must match your PyTorch installation |

### GPU VRAM Guidelines

| VRAM | What You Can Run |
|---|---|
| 8 GB | 7B LLM (quantized) + XTTS v2 — not simultaneously |
| 12–16 GB | 7B LLM + XTTS v2 comfortably |
| 24 GB | 13B+ LLM + XTTS v2 + StyleTTS2 concurrently |
| 24 GB+ | Voice Box sub-engines vary (LuxTTS ~1 GB; Qwen 1.7B ~6 GB; Chatterbox ~3 GB) |

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/thecrazyphysicist369/debater.git
cd debater
```

### 2. Vendor VoiceBox source (for Voice Box engine)

The embedded VoiceBox backend lives at `backend/third_party/voicebox`. If that folder is missing after clone:

```bash
git clone --depth 1 https://github.com/jamiepine/voicebox.git backend/third_party/voicebox
```

XTTS and StyleTTS2 work without this step. Voice Box requires it.

### 3. Set up the backend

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

# Core TTS + app dependencies (XTTS, StyleTTS2, FastAPI, training/optimize stack)
pip install -r requirements.txt
```

**If runtime logs show `torch.cuda.incompatible` or `no kernel image is available`:** your installed PyTorch was built without CUDA kernels for your GPU (typical with **cu121** wheels on **RTX 50-series**). Run `scripts\install_torch_cu128.bat`, restart the backend, and confirm with:

`python -c "import torch; x=torch.ones(1,device='cuda'); print(float(x*2))"` (should print `2.0`).

**After upgrading to PyTorch 2.9+,** Coqui may require `torchcodec`: run `pip install "coqui-tts[codec]"` in `backend\.venv` (already reflected in `requirements.txt` as `coqui-tts[codec]`).

**Windows + TorchCodec (`Could not load libtorchcodec` / FFmpeg):** TorchCodec's DLLs need a **shared** FFmpeg build (DLLs like `avcodec-*.dll`), not only `ffmpeg.exe`. Install FFmpeg **Shared** and restart your terminal so `PATH` updates:

```bash
scripts\setup_ffmpeg_shared.bat
```

Or: `winget install -e --id Gyan.FFmpeg.Shared`. Optionally set `DEBATER_FFMPEG_BIN` to the folder that contains those DLLs (usually `...\bin`). Match PyTorch CUDA when reinstalling TorchCodec: `pip install --upgrade torchcodec --index-url https://download.pytorch.org/whl/cu128`.

### 4. (Optional) Install Voice Box dependencies

Voice Box pulls in additional ML packages (Qwen3-TTS, LuxTTS, Chatterbox, pedalboard, etc.). **Install only if you want the Voice Box engine** — XTTS and StyleTTS2 do not need this step.

The Debater uses a **trimmed** requirements file (`backend/requirements-voicebox.txt`) that includes only the five **clone** sub-engines exposed in Voice Lab. It **does not** install Kokoro, misaki, or `pyopenjtalk` (those require a C++ toolchain on Windows and are preset-only in upstream VoiceBox).

```bash
# From repo root (Windows)
scripts\install_voicebox.bat
```

Or manually:

```bash
cd backend
.venv\Scripts\activate
pip install -r requirements-voicebox.txt
pip install --no-deps chatterbox-tts hume-tada
```

**If install fails on `pyopenjtalk` / `cmake` / `nmake`:** you are likely installing the full upstream `third_party/voicebox/backend/requirements.txt` by mistake. Use `backend/requirements-voicebox.txt` instead (the install script does this automatically).

**If LuxTTS fails:** ensure Git is installed (pip clones `LinaCodec` and `LuxTTS` from GitHub). Piper phonemize wheels: `--find-links https://k2-fsa.github.io/icefall/piper_phonemize.html`.

First use of each Voice Box sub-engine downloads its Hugging Face weights via `huggingface_hub` (triggered by `Qwen3TTSModel.from_pretrained()` and similar calls inside the embedded VoiceBox backend). By default they land in the standard HF cache:

- **Windows:** `%USERPROFILE%\.cache\huggingface\hub\`
- **Linux/macOS:** `~/.cache/huggingface/hub/`

Set **`VOICEBOX_MODELS_DIR`** before starting the backend to redirect downloads (VoiceBox sets `HF_HUB_CACHE` from this). The `data/voicebox/` folder holds VoiceBox's SQLite DB and mirrored profile audio — not necessarily the multi-GB Qwen weights.

### 5. Set up the frontend

```bash
cd frontend
npm install
```

### 6. Ensure Ollama is running

```bash
# Pull a model if you haven't already
ollama pull llama3.1

# Ollama should be running on http://localhost:11434
ollama serve
```

### 7. Start the app

**Windows (recommended):**
```bash
start.bat
```

This runs everything in **one console window**: it builds the React UI, starts Ollama in the background (no extra window), and launches the FastAPI backend, which also serves the UI. Your browser opens to **http://localhost:8000** automatically.

| Command | What it does |
|---|---|
| `start.bat` | Build (if needed) and run. The window *is* the app — press `Ctrl+C` to stop. Rebuilds the UI automatically when `frontend/src` is newer than `frontend/dist`. |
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
| `data/voices/` | Voice Lab profiles (normalized WAV, `metadata.json`, `preview.wav` per speaker) |
| `data/voicebox/` | Embedded VoiceBox SQLite DB (`voicebox.db`), mirrored profile samples, generations cache |
| `data/outputs/` | Generated debate audio files |
| `data/debater.db` | Local SQLite database (chats, messages, voice profile index) |

After a fresh `git clone`, run the app once; these directories are created as needed. To **pre-download** XTTS and StyleTTS2 weights without loading them in VRAM, run **`setup_models.bat`** from the project root (Windows).

---

## Installing Voice Models

TTS weights download automatically on first use. You can also pre-load engines from the **Generate** tab ("Load Model") or use the scripts below.

### XTTS v2 (Coqui)

Installed via `coqui-tts[codec]` in `requirements.txt`. Weights (~1.8 GB) cache under `~/.local/share/tts/` (or `%LOCALAPPDATA%\tts` on Windows). Pre-download:

```bash
cd backend
.venv\Scripts\activate
python -c "from TTS.api import TTS; TTS('tts_models/multilingual/multi-dataset/xtts_v2')"
```

### StyleTTS2

Installed via the `styletts2` package. LibriTTS checkpoint and helpers cache under `%USERPROFILE%\.cache\cached_path\`. Pre-download without VRAM:

```bash
cd backend
.venv\Scripts\activate
python scripts\prefetch_styletts2.py
```

(Uses [yl4579/StyleTTS2-LibriTTS](https://huggingface.co/yl4579/StyleTTS2-LibriTTS), not the LJSpeech checkpoint.)

### Voice Box (embedded)

Requires `backend/third_party/voicebox` and `pip install -r requirements-voicebox.txt` (see [step 4](#4-optional-install-voice-box-dependencies)).

**When weights download:** Voice upload and profile creation do **not** download TTS models. Weights are fetched **lazily** on the first synthesis — typically when `preview.wav` is generated after you create a profile, or when you generate debate audio. You can also pre-warm the default Qwen 1.7B from **Generate → Load Model** (`POST /api/models/tts/load/voicebox`).

**Download progress:** Hugging Face `tqdm` progress bars appear in the **backend terminal** (the `start.bat` console), not in the in-app runtime log panel. Runtime logs show upload/conversion/profile events (`voice.upload.*`, `voicebox.profile.created`, `voice.preview.render`) and explicit load events (`model.load.start`, `voicebox.model.loaded`) only when you click **Load Model**.

| Sub-engine | Hugging Face repo (default size) | Approx. size |
|---|---|---|
| **Qwen3-TTS** | `Qwen/Qwen3-TTS-12Hz-1.7B-Base` (or `0.6B-Base`) | ~4 GB / ~1.5 GB |
| **LuxTTS** | `YatharthS/LuxTTS` | ~1 GB |
| **Chatterbox** | per upstream VoiceBox config | ~3 GB |
| **Chatterbox Turbo** | per upstream VoiceBox config | varies |
| **TADA** | per upstream VoiceBox config | 1B / 3B |

Supported **clone** engines in Voice Lab:

| Sub-engine | Languages (typical) | Notes |
|---|---|---|
| **Qwen3-TTS** | 10 | `0.6B` / `1.7B`; default for new profiles |
| **LuxTTS** | English | Lightweight, CPU-friendly |
| **Chatterbox Multilingual** | 23 | Broad language coverage |
| **Chatterbox Turbo** | English | Fast; paralinguistic tags if present in text |
| **TADA** | 10 | HumeAI; `1B` / `3B` sizes |

Preset-only engines (Kokoro, Qwen CustomVoice) are **not** exposed in Voice Lab — cloning only.

### Loading Models in the App

Go to **Generate → Step 3 ("Configure & Generate")**. Each engine shows load status. Click **Load Model** to warm XTTS, StyleTTS2, or Voice Box (loads default Qwen 1.7B for Voice Box). A green checkmark means ready.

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

XTTS v2 from Coqui TTS uses a short reference audio clip (10–20 seconds) to extract speaker embeddings. These embeddings capture vocal characteristics — pitch, timbre, speaking pace — and apply them to synthesized speech. The model supports multilingual output and runs on CUDA GPUs. Advanced creation/synthesis knobs are editable per profile in Voice Lab.

### Voice Cloning (StyleTTS2)

StyleTTS2 uses a diffusion-based approach with style transfer. It takes a reference audio clip and transfers the speaking style to generated text. It tends to produce more expressive output but may require more VRAM. Per-profile `alpha`, `beta`, `diffusion_steps`, and related settings are stored in `metadata.json`.

### Voice Cloning (Voice Box)

Voice Box is embedded from [jamiepine/voicebox](https://github.com/jamiepine/voicebox) and initialized at app startup (`data/voicebox/`). When you create a **Voice Box** profile:

1. Debater saves `sample.wav` under `data/voices/{name}/`
2. A mirrored VoiceBox profile is created (UUID stored as `voicebox_profile_id` in `metadata.json`)
3. The sample is registered with **reference text** — the transcript of what the speaker says in the clip (manual entry, **Transcribe now**, or auto-transcribe on create via Whisper)
4. `preview.wav` is generated through VoiceBox's chunked TTS pipeline

**Creation parameters:** default sub-engine, profile language (23 codes), description, personality, Whisper model for transcription.

**Synthesis parameters (saved per profile):** sub-engine override, model size (Qwen/TADA), seed, instruct, `max_chunk_chars`, `crossfade_ms`, normalize, personality rewrite toggle, optional **effects chain** (pitch shift, reverb, delay, chorus, compressor, gain, filters) with built-in presets (Robotic, Radio, Echo Chamber, Deep Voice).

On **Generate**, each speaker uses their assigned profile's engine — a debate can mix XTTS, StyleTTS2, and Voice Box voices in one output.

Voice Box profiles use the **full** uploaded `sample.wav` as reference audio (no XTTS-style splitting into 30-second segments). Reference text is required for cloning — enter it manually, use **Transcribe now**, or enable auto-transcribe on create.

---

## Voice Optimization & Fine-tuning

*(XTTS v2 and StyleTTS2 only — not available for Voice Box profiles.)*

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
2. Each speaker turn is synthesized individually using the **assigned voice profile** (engine + per-profile synthesis settings)
3. Segments are stitched with 0.5-second pauses between turns
4. The final output is a single WAV file served via the `/audio/` endpoint

### API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/api/health` | GET | Health check |
| `/api/chats/upload` | POST | Upload and parse a WhatsApp `.txt` export |
| `/api/chats/` | GET | List all uploaded chats |
| `/api/chats/{id}` | DELETE | Delete a chat and its messages |
| `/api/chats/{id}/dates` | GET | Get date summaries for a chat |
| `/api/chats/{id}/speakers` | GET | Distinct speakers (optional `dates` query) |
| `/api/chats/{id}/messages` | GET | Get messages, optionally filtered by date |
| `/api/topics/detect` | POST | Detect debate topics in selected dates |
| `/api/voices/defaults` | GET | Default creation/synthesis params for all engines |
| `/api/voices/transcribe-sample` | POST | Transcribe an audio clip (Voice Box / Whisper) |
| `/api/voices/` | GET | List voice profiles |
| `/api/voices/` | POST | Create a voice profile (multipart: name, engine, file, params) |
| `/api/voices/{id}` | GET | Get profile detail (creation + synthesis params) |
| `/api/voices/{id}` | PATCH | Update profile name, tags, params; regenerates preview if needed |
| `/api/voices/{id}` | DELETE | Delete profile (and mirrored VoiceBox profile if applicable) |
| `/api/voices/{id}/preview/regenerate` | POST | Force-regenerate `preview.wav` |
| `/api/training/optimize` | POST | Start hyperparameter optimization (XTTS / StyleTTS2) |
| `/api/training/finetune` | POST | Start XTTS fine-tune |
| `/api/training/active` | GET | Currently running training job, if any |
| `/api/training/{job_id}/status` | GET | Poll loss history and best parameters |
| `/api/training/{job_id}/stop` | POST | Stop run and keep best result |
| `/api/generate/` | POST | Generate full debate audio (`speaker_voice_map` optional) |
| `/api/generate/history` | GET | List previous generations |
| `/api/models/` | GET | List Ollama models and available TTS engines |
| `/api/models/tts/status` | GET | Load status for xtts, styletts2, voicebox |
| `/api/models/tts/load/{engine}` | POST | Preload TTS engine (`xtts`, `styletts2`, `voicebox`) |
| `/api/models/tts/locations` | GET | Hint paths for on-disk model caches |
| `/api/models/runtime-logs` | GET | Recent backend runtime events |
| `/api/models/runtime-logs` | DELETE | Clear runtime log buffer |

Static: `/audio/*` (generated debates), `/voice-samples/*` (profile previews and samples).

---

## Project Structure

```
the_debater/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app, SPA, VoiceBox init on startup
│   │   ├── config.py               # Paths, Ollama URL, preview scripts
│   │   ├── database.py             # Async SQLAlchemy (debater.db)
│   │   ├── models.py               # ORM: Chat, Message, VoiceProfile, GeneratedAudio
│   │   ├── schemas.py              # Pydantic request/response models
│   │   ├── parser.py               # WhatsApp chat parser (12h + 24h)
│   │   ├── routers/
│   │   │   ├── chats.py            # Upload, dates, speakers, messages
│   │   │   ├── topics.py           # Topic detection
│   │   │   ├── voices.py           # Voice profiles + VoiceBox mirror + transcribe
│   │   │   ├── generate.py         # Debate audio pipeline
│   │   │   ├── training.py         # Optimize / fine-tune jobs
│   │   │   └── models.py           # Ollama + TTS engine listing / load
│   │   └── services/
│   │       ├── ollama.py
│   │       ├── tts_xtts.py
│   │       ├── tts_styletts.py
│   │       ├── tts_voicebox.py     # Adapter: mirror profiles, synthesize
│   │       ├── voicebox_runtime.py # Bootstrap embedded VoiceBox backend
│   │       ├── voice_metadata.py   # Per-profile defaults (xtts/styletts2/voicebox)
│   │       ├── audio.py            # Stitching, script parsing
│   │       ├── reference_audio.py  # XTTS reference chunking
│   │       ├── runtime_log.py
│   │       └── voice_optimize/     # Optuna search, losses, XTTS fine-tune
│   ├── third_party/
│   │   └── voicebox/               # Vendored jamiepine/voicebox (git clone)
│   ├── scripts/
│   │   ├── prefetch_styletts2.py
│   │   └── test_voicebox_create.py   # Dev repro: create profile + synthesize
│   ├── requirements.txt
│   └── requirements-voicebox.txt   # Optional Voice Box stack
├── docs/
│   └── screenshots/                # README UI images (dashboard, voice-lab)
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── api/client.js
│   │   ├── components/
│   │   │   ├── VoiceBoxFields.jsx  # Voice Box form + effects UI
│   │   │   ├── TrainingPanel.jsx
│   │   │   ├── VoiceCard.jsx
│   │   │   └── ...
│   │   └── pages/
│   │       ├── Dashboard.jsx
│   │       ├── VoiceLab.jsx        # XTTS / StyleTTS2 / Voice Box
│   │       └── Generate.jsx        # Speaker → profile assignment
│   └── dist/                       # Built UI (served by FastAPI)
├── scripts/
│   ├── install_voicebox.bat
│   ├── install_torch_cu128.bat
│   ├── setup_ffmpeg_shared.bat
│   └── ...
├── data/                           # Created at runtime (gitignored)
├── setup_models.bat
├── start.bat
├── restart.bat
└── stop.bat
```

---

## Configuration

Edit `backend/app/config.py` to change:

- **`OLLAMA_BASE_URL`** — Default: `http://localhost:11434`. Change if Ollama runs on a different port.
- **`DATA_DIR`** — Root for `voices/`, `outputs/`, `voicebox/`, and `debater.db`.
- **`VOICEBOX_DATA_DIR`** — VoiceBox SQLite and mirrored profile storage (`data/voicebox/`).
- **`DATABASE_URL`** — Debater SQLite location.

VoiceBox honors **`VOICEBOX_MODELS_DIR`** (via Hugging Face hub cache) if set before startup — same as upstream VoiceBox.

---

## Troubleshooting

### Voice Box missing from the TTS dropdown

The UI is served from `frontend/dist/`. After changing frontend code, run `start.bat --build` or `npm run build` in `frontend/`. `start.bat` also rebuilds automatically when `frontend/src` is newer than the last build.

### Voice Box install fails on `pyopenjtalk` / CMake

Use `scripts\install_voicebox.bat` (installs `backend/requirements-voicebox.txt`), not the full upstream `third_party/voicebox/backend/requirements.txt`. The trimmed list omits Kokoro, misaki, and `pyopenjtalk` (preset-only engines that need a C++ toolchain on Windows).

### HTTP 500 when creating a Voice Box profile

Common causes and fixes:

| Symptom | Likely cause | Fix |
|---|---|---|
| Logs stop after `reference.split.done` | VoiceBox DB session failed to initialize | Restart the backend after updating; ensure `backend/third_party/voicebox` exists |
| `Profile already exists` on retry | Orphaned row in VoiceBox SQLite from a failed attempt | Delete the stale row from `data/voicebox/voicebox.db` (`profiles` table) or use a different profile name |
| Preview fails after profile created | First-time model download or GPU OOM | Watch the backend console for HF download progress; try **Load Model** on Generate first; use a smaller Qwen size (`0.6B`) |
| `Reference text is required` | Missing transcript for cloning | Enter reference text manually or use auto-transcribe |

Repro script (optional): `python backend/scripts/test_voicebox_create.py path\to\sample.wav`

### No model download lines in the runtime log panel

Expected. Voice Box model downloads are driven by embedded VoiceBox + `huggingface_hub` inside the synthesis path. Progress bars go to the **terminal** running uvicorn. Use **Generate → Load Model** for Voice Box to get `model.load.start` / `voicebox.model.loaded` entries in `/api/models/runtime-logs`.

### `third_party/voicebox` not in Git

The VoiceBox source tree is vendored locally and listed in `.gitignore` (large upstream repo). After clone, run:

```bash
git clone --depth 1 https://github.com/jamiepine/voicebox.git backend/third_party/voicebox
```

---

## License

MIT
