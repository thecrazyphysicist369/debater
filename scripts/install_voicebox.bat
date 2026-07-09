@echo off
setlocal EnableExtensions
cd /d "%~dp0..\backend"

if not exist .venv (
  echo ERROR: Backend virtual environment not found.
  echo Create it first: cd backend ^&^& python -m venv .venv
  exit /b 1
)

if not exist "third_party\voicebox\backend\main.py" (
  echo ERROR: VoiceBox source missing.
  echo Run: git clone --depth 1 https://github.com/jamiepine/voicebox.git third_party\voicebox
  exit /b 1
)

call .venv\Scripts\activate.bat

echo.
echo Installing VoiceBox dependencies (clone engines only — no Kokoro/misaki)...
echo.

python -m pip install --upgrade pip
if errorlevel 1 goto :failed

python -m pip install -r requirements-voicebox.txt
if errorlevel 1 goto :failed

python -m pip install --no-deps chatterbox-tts hume-tada
if errorlevel 1 goto :failed

echo.
echo VoiceBox dependencies installed successfully.
echo Load a Voice Box model from Generate -^> Load Model, or create a profile in Voice Lab.
exit /b 0

:failed
echo.
echo ERROR: VoiceBox install failed. See messages above.
echo.
echo Common fixes on Windows:
echo   - Install PyTorch with CUDA first: scripts\install_torch_cu128.bat
echo   - Install Git for LuxTTS git dependencies
echo   - If LuxTTS/piper-phonemize fails, try: pip install piper-phonemize --find-links https://k2-fsa.github.io/icefall/piper_phonemize.html
echo.
echo Note: Full upstream voicebox requirements include Kokoro/misaki/pyopenjtalk
echo which need Visual Studio C++ build tools. This app uses a trimmed requirements file.
exit /b 1
