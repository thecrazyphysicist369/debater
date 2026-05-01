@echo off
title The Debater - Model Setup
echo.
echo  ============================================
echo   The Debater - Download Voice Models
echo  ============================================
echo.

set "BASE_DIR=%~dp0"
cd /d "%BASE_DIR%backend"

if not exist ".venv" (
    echo  ERROR: Backend virtual environment not found.
    echo  Run start.bat first to create it automatically.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat

echo.
echo  [1/2] Downloading XTTS v2 model (~1.8 GB)...
echo  This will be cached locally and reused.
echo.
python -c "from TTS.api import TTS; print('Downloading XTTS v2...'); TTS('tts_models/multilingual/multi-dataset/xtts_v2'); print('XTTS v2 ready!')"
if %errorlevel% neq 0 (
    echo.
    echo  WARNING: XTTS v2 download failed. You can try again later.
    echo.
)

echo.
echo  [2/2] Downloading StyleTTS2 weights (LibriTTS checkpoint + utils)...
echo.
python scripts\prefetch_styletts2.py
if %errorlevel% neq 0 (
    echo.
    echo  WARNING: StyleTTS2 download failed. You can try again later.
    echo.
)

echo.
echo  ============================================
echo   Model setup complete!
echo   Run start.bat to launch the app.
echo  ============================================
echo.
pause
